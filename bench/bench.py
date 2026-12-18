#!/usr/bin/env python3
"""Run a benchmark run of every skill's evals, its complete rate and its follow rate, and record it in SQLite.

    python3 bench/bench.py --model <id> [--vendor claude|codex] [--concurrency <n>]
                           [--only follow-rate|complete-rate] [--db <path>]

A benchmark run measures one model two ways, each with an evaluator of its
own in evaluator/: the complete rate (complete_rate_evaluator.py), how
often the model reaches a task's outcome, on each of a case's two sides,
without the skill and with it, and the follow rate (follow_rate_evaluator.py), how well it follows a skill's instructions
with the skill loaded. On Claude Code (`--vendor claude`, the default) or
Codex (`--vendor codex`), bench.py:

  1. refuses a working tree with uncommitted changes, the database left out,
     so the commit it records is the one that ran;
  2. checks the prerequisites, before any billed run: the vendor's CLI on
     PATH at the version evaluator/eval_runner/pins.py pins; for Claude Code,
     `bubblewrap` (bwrap) and `socat` for its sandbox; for Codex, `codex`
     signed in and `node` for its regex and tool graders, and, when the
     follow rate runs, the judge model pins.py pins for Codex's llm graders;
     for both, PyYAML, a TMPDIR that is set and lies outside /tmp, /var/tmp
     and the repo, and `ast-grep` 0.39.5 on PATH, which
     setup-annotation-guard's evals need and can't install inside the sandbox;
  3. finds every skill with evals: skills/<name>/tests/evals/, its cases the
     directories there other than results, mocks and benchmarks; the
     complete rate's are those with an outcome check (a post-check.sh and a
     baseline-prompt.md beside its case.yaml); and every suite with evals,
     suites/<name>/tests/evals/, a set of skills measured together, whose
     cases with an outcome check the complete rate runs too, and the follow
     rate none; it refuses a skills tree with a skill whose outcome cases
     are all controls, read with check-evals.py's all_controls(), as
     check-evals.py refuses that skill, since such a skill leaves its
     complete rate gap nothing to measure; it names each skill and each
     suite with its case count;
  4. prints the number of billed runs of both evaluators, COMPLETE_RUNS for
     each side of each case with an outcome check, a skill's or a suite's,
     twice COMPLETE_RUNS a case, and FOLLOW_RUNS for every skill's case, and
     asks once, yes or no;
  5. runs complete_rate_evaluator.py, then follow_rate_evaluator.py, each
     once, from the repo root, with `. --vendor <vendor> --model <id>
     --concurrency <n>` (default CONCURRENCY, 1 to 8: the most runs each
     evaluator has alive at once, each run of a case, or of a side of one,
     one) and its --output bench-<id>/complete-rate or
     bench-<id>/follow-rate, which each evaluator takes as a directory under
     TMPDIR; each runs its own number of runs a case. When
     the first fails as a whole (no report.json, an exit status other than
     0, 1 or 2) or is interrupted, the second never starts and nothing is
     recorded; likewise when the second does;
  6. checks each report against what it asked for (vendor, model, commit,
     runs per case, for the complete rate on each side, and a summary of
     each side) and the follow rate's judge (each vendor judges itself), and
     writes one benchmark run: its vendor, model, CLI version, commit, skills hash, judge,
     the tokens and duration of every run, both sides' included, the
     --concurrency it ran with, and its suites hash, the tree ID of
     suites/, NULL at a commit with none; a
     `complete_results` row per side of each case with an outcome check, its
     `arm` `without` or `with`, its runs, how many reached the outcome, how
     many errored, `control`: 1 for a control, a case whose post-check.sh
     says `# a control case:` at the recorded skills tree (a suite's case,
     at the recorded suites tree), 0 for any other, one that states no kind
     among them (docs/writing-cases.md), and `suite`: the suite's name for a
     suite case's row, whose `skill` holds that name too, NULL for a skill's; a `follow_results` row per case, its runs, passes, errors and
     score; and a `graders` row per grader of each case, how many runs it
     passed in.

`--only follow-rate` or `--only complete-rate` runs that evaluator alone and
writes nothing to the database: a benchmark run holds both rates.

Existing databases need the explicit offline `python3 bench/migrate.py` migration
before recording. It adds the skills_hash, concurrency, suites_hash and
suites_partial columns and complete_results' control and suite columns a
database lacks, backfills local skills tree IDs, and marks each
complete_results row a control or not from its run's skills tree, without
running evaluators; a past run's concurrency, suites hash and suites
partial flag stay NULL, as nothing recorded them and no suites/ existed, and
so does the control of a row whose tree isn't in the clone, and every past
row's suite. New databases include them all from creation.

An evaluator exiting 1 (a run failed or missed) or 2 (a run it couldn't judge)
has finished: what its report.json holds is recorded. A skill's case missing
from it, one with fewer runs than asked for, or a run it couldn't judge,
counted as an error, makes the benchmark run partial, and so does a complete
rate case's side that never started, ran short or had an error, or a change
under skills/ while it ran: it is recorded all the same, marked so. A suite
case's shortfall, or a change under suites/ while it ran, marks
suites_partial instead, and never partial: the skill report reads one, the
suite area the other. A case's score is the mean of its runs that were scored, none when
none was; its complete rate the share of its checked runs that reached the
outcome.

Only scores and the benchmark run's fields go in the database: no transcript,
reply, prompt, grader explanation, evidence, outcome log or the reason a run
was unable. The repo is public.
"""

import argparse
import datetime
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The evaluators and their eval_runner package live in evaluator/.
EVALUATOR = ROOT / "evaluator"
sys.path.insert(0, str(EVALUATOR))
from eval_runner.pins import BACKEND_VERSIONS, CODEX_JUDGE_EFFORT, CODEX_JUDGE_MODEL, SELF_JUDGE_TRANSPORT  # noqa: E402

DEFAULT_DB = ROOT / "site" / "bench.db"
FOLLOW_RUNS = 3
# The complete rate runs more: three runs can't tell 2/3 from 3/3. As many
# on each side of a case, so the gap between them is measured on equal footing.
COMPLETE_RUNS = 10
# A complete rate case's two sides, the `arm` of its rows: without the skill,
# sent its baseline prompt, and with it, sent its prompt.md.
SIDES = ("without", "with")
CONCURRENCY = 4
NOT_CASES = {"results", "mocks", "benchmarks"}
VENDORS = ("claude", "codex")
RATES = ("complete-rate", "follow-rate")
EVALUATORS = {"complete-rate": "complete_rate_evaluator.py", "follow-rate": "follow_rate_evaluator.py"}
RUNS = {"complete-rate": COMPLETE_RUNS, "follow-rate": FOLLOW_RUNS}
SIDE_NAMES = {"without": "without the skill", "with": "with the skill"}
# The ast-grep setup-annotation-guard's evals need on PATH: the version its
# tests/requirements.txt pins by hash. Without it the skill stops at its
# install step, and the benchmark would score the environment, not the skill.
AST_GREP_VERSION = "0.39.5"
TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")

SCHEMA = """
CREATE TABLE IF NOT EXISTS benchmark_runs (
  id INTEGER PRIMARY KEY,
  started_at TEXT NOT NULL,
  vendor TEXT NOT NULL,
  model TEXT NOT NULL,
  cli_version TEXT NOT NULL,
  commit_sha TEXT NOT NULL,
  partial INTEGER NOT NULL,
  judge_transport TEXT NOT NULL,
  judge_model TEXT NOT NULL,
  follow_runs_per_case INTEGER NOT NULL,
  complete_runs_per_case INTEGER NOT NULL,
  input_tokens INTEGER,
  cached_input_tokens INTEGER,
  output_tokens INTEGER,
  duration_seconds REAL,
  skills_hash TEXT,
  concurrency INTEGER,
  suites_hash TEXT,
  suites_partial INTEGER
);
CREATE TABLE IF NOT EXISTS complete_results (
  benchmark_run_id INTEGER NOT NULL REFERENCES benchmark_runs(id),
  skill TEXT NOT NULL,
  case_name TEXT NOT NULL,
  arm TEXT NOT NULL,
  runs INTEGER NOT NULL,
  reached INTEGER NOT NULL,
  errors INTEGER NOT NULL,
  input_tokens INTEGER,
  cached_input_tokens INTEGER,
  output_tokens INTEGER,
  duration_seconds REAL,
  usage_runs INTEGER NOT NULL,
  timed_runs INTEGER NOT NULL,
  control INTEGER,
  suite TEXT,
  PRIMARY KEY (benchmark_run_id, skill, case_name, arm)
);
CREATE TABLE IF NOT EXISTS follow_results (
  benchmark_run_id INTEGER NOT NULL REFERENCES benchmark_runs(id),
  skill TEXT NOT NULL,
  case_name TEXT NOT NULL,
  runs INTEGER NOT NULL,
  passes INTEGER NOT NULL,
  errors INTEGER NOT NULL,
  score REAL,
  input_tokens INTEGER,
  cached_input_tokens INTEGER,
  output_tokens INTEGER,
  duration_seconds REAL,
  usage_runs INTEGER NOT NULL,
  timed_runs INTEGER NOT NULL,
  PRIMARY KEY (benchmark_run_id, skill, case_name)
);
CREATE TABLE IF NOT EXISTS graders (
  benchmark_run_id INTEGER NOT NULL REFERENCES benchmark_runs(id),
  skill TEXT NOT NULL,
  case_name TEXT NOT NULL,
  grader TEXT NOT NULL,
  position INTEGER NOT NULL,
  weight REAL NOT NULL,
  runs INTEGER NOT NULL,
  passes INTEGER NOT NULL,
  type TEXT,
  config TEXT,
  description TEXT,
  votes TEXT,
  PRIMARY KEY (benchmark_run_id, skill, case_name, grader)
);
"""


def die(msg, code=1):
    print(f"bench: {msg}", file=sys.stderr)
    sys.exit(code)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def connect(db):
    db = Path(db)
    check_database(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    con.commit()
    return con


def check_database(db):
    """Refuse an old schema without writing, before any billed work."""
    db = Path(db).resolve()
    if not db.exists():
        return
    con = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
    try:
        columns = {r[1] for r in con.execute("PRAGMA table_info(benchmark_runs)")}
        results = {r[1] for r in con.execute("PRAGMA table_info(complete_results)")}
        if (columns and not {"skills_hash", "concurrency", "suites_hash", "suites_partial"} <= columns) \
                or (results and not {"control", "suite"} <= results):
            raise ValueError("database needs an explicit migration: python3 bench/migrate.py --db " + str(db))
    finally:
        con.close()


def skills_hash(commit, top="skills"):
    """The local Git tree ID covers every skills path, blob, mode and symlink.

    A tree ID is independent of its containing commit. Disable lazy fetching
    and replacement objects so historical identity is local and immutable.
    None means the recorded source's skills tree is unavailable locally.
    """
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", str(commit)):
        return None
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
    ref = f"{commit}:{top}"
    kind = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-t", ref],
                          env=env, capture_output=True, text=True)
    if kind.returncode or kind.stdout.strip() != "tree":
        return None
    result = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", ref],
                            env=env, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def suites_hash(commit):
    """The tree ID of suites/ at the commit, as skills_hash() reads skills/'s:
    a suite's cases sit outside skills/, so a benchmark run's identity
    covers them through this. None when the commit has no suites/ tree."""
    return skills_hash(commit, "suites")


# check-evals.py, beside bench/, holds the one reading of a case's statement
# of its kind, and the check that a skill's outcome cases aren't all
# controls. Found from this file, so a test that points ROOT at another
# repo still reads it.
CHECK_EVALS = Path(__file__).resolve().parent.parent / "check-evals.py"


def _check_evals():
    spec = importlib.util.spec_from_file_location("check_evals", CHECK_EVALS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def controls(tree, cases):
    """{(skill, case): 1 or 0} for each case of `cases`, read from the
    skills tree `tree` (a skills_hash) in the local Git objects: 1 when the
    case's post-check.sh says it is a control, `# a control case:` and no
    other kind, 0 when it doesn't, or can't be read there. None when the tree
    itself isn't in the clone. Nothing is fetched, as in skills_hash()."""
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", str(tree)):
        return None
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
    kind = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-t", tree], env=env, capture_output=True, text=True)
    if kind.returncode or kind.stdout.strip() != "tree":
        return None
    is_control = _check_evals().is_control
    out = {}
    for skill, case in cases:
        blob = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob",
                               f"{tree}:{skill}/tests/evals/{case}/post-check.sh"],
                              env=env, capture_output=True)
        text = blob.stdout.decode("utf-8", "replace") if blob.returncode == 0 else ""
        out[(skill, case)] = int(is_control(text))
    return out


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def has_outcome(skill, case, top="skills"):
    """Whether a case has an outcome check, and so a complete rate: a
    post-check.sh and a baseline-prompt.md. A post-check.sh alone is
    claude plugin eval's own check after a run. top is skills, or suites
    for a suite's case."""
    d = ROOT / top / skill / "tests" / "evals" / case
    return (d / "post-check.sh").is_file() and (d / "baseline-prompt.md").is_file()


def skills_with_evals(top="skills"):
    """{skill: [case, ...]} for each skills/<name>/tests/evals/ that holds a case."""
    found = {}
    for evals in sorted((ROOT / top).glob("*/tests/evals")):
        cases = sorted(p.name for p in evals.iterdir() if p.is_dir() and p.name not in NOT_CASES)
        if cases:
            found[evals.parent.parent.name] = cases
    return found


def suites_with_evals():
    """{suite: [case, ...]} for each suites/<name>/tests/evals/ that holds a case."""
    return skills_with_evals("suites")


def grader_description(commit, case_dir, grader):
    """The prose of a grader's file at the commit, its frontmatter left out.

    case_dir is the case's directory relative to skills/. None when there is
    no commit, or no such file in it.
    """
    if not commit or not case_dir:
        return None
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:skills/{case_dir}/graders/{grader}.md"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    text = r.stdout
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        text = text[end + 4:] if end >= 0 else ""
    return text.strip() or None


def pending(run):
    """A run the evaluator never started."""
    if run.get("category") == "not_run":
        return True
    js = run.get("judgments") or []
    return run.get("status") == "unable" and bool(js) and all(j.get("category") == "not_run" for j in js)


def votes_of(j):
    """An LLM judge's votes on one judgment: the evaluator's own (Codex), else
    the native evaluator's (Claude Code)."""
    v = j.get("votes")
    if not isinstance(v, list):
        v = ((j.get("evidence") or {}).get("native") or {}).get("judgeVotes")
    return v if isinstance(v, list) and v and all(type(x) is bool for x in v) else None


def tally_graders(runs):
    """{grader: [weight, runs, passes, type, config]} and its votes, over a case's runs.

    A judgment counts in the runs that evaluated it; an unable one in neither.
    """
    seen, votes = {}, {}
    for i, run in enumerate(runs):
        for j in run.get("judgments") or []:
            name = j.get("name")
            if not name:
                continue
            cfg = j.get("config") or {}
            if name not in seen:
                w = cfg.get("weight", 1)
                seen[name] = [float(w) if isinstance(w, (int, float)) and not isinstance(w, bool) else 1.0, 0, 0,
                              cfg.get("type"), {k: v for k, v in cfg.items() if k not in ("type", "weight")}]
            g = seen[name]
            if j.get("status") == "evaluated" and type(j.get("passed")) is bool:
                g[1] += 1
                g[2] += j["passed"]
            jv = votes_of(j)
            if jv:
                votes.setdefault(name, ["-"] * len(runs))[i] = "".join("P" if v else "F" for v in jv)
    return seen, {k: " ".join(v) for k, v in votes.items()}


def costs(runs):
    """(input, cached and output tokens, duration, usage_runs, timed_runs) of
    a case's runs: summed over the runs that have them, None with none, and
    the number of those runs, so a cost a run divides by them and not by
    every run: an errored run that reported no usage would make each run
    look cheaper."""
    usage = [r.get("usage") for r in runs if isinstance(r.get("usage"), dict)]
    durations = [r.get("duration_seconds") for r in runs
                 if isinstance(r.get("duration_seconds"), (int, float)) and not isinstance(r.get("duration_seconds"), bool)]
    return (*((sum(u.get(k) or 0 for u in usage) for k in TOKENS) if usage else (None,) * 3),
            round(sum(durations), 3) if durations else None, len(usage), len(durations))


def follow_row(skill, name, runs):
    """(skill, case, runs, passes, errors, score, costs...): an `unable` run is
    an error, and the score is the mean of the runs that were scored, None
    with none."""
    scores = [r["score"] for r in runs if isinstance(r.get("score"), (int, float)) and r.get("status") != "unable"]
    return (skill, name, len(runs), sum(1 for r in runs if r.get("status") == "passed"),
            sum(1 for r in runs if r.get("status") == "unable"),
            sum(scores) / len(scores) if scores else None, *costs(runs))


def errored(run):
    """A complete rate run whose outcome is an error: no tree to check, or a
    check that couldn't run."""
    o = run.get("outcome")
    return not isinstance(o, dict) or o.get("status") not in ("reached", "missed")


def complete_row(skill, name, arm, runs):
    """(skill, case, arm, runs, reached, errors, costs...): one side's row."""
    errors = sum(1 for r in runs if errored(r))
    reached = sum(1 for r in runs if not errored(r) and r["outcome"]["status"] == "reached")
    return (skill, name, arm, len(runs), reached, errors, *costs(runs))


def load(path, rate):
    """One evaluator's report.json, checked to be that evaluator's, run."""
    try:
        data = json.loads(Path(path).read_text())
    except json.JSONDecodeError as e:
        raise ValueError(f"{path}: not JSON ({e})")
    except OSError as e:
        raise ValueError(f"{path}: {e.strerror or e}")
    if not isinstance(data, dict) or data.get("schema_version") != 3 or not isinstance(data.get("cases"), list):
        raise ValueError(f"{path}: not a report.json of follow_rate_evaluator.py or complete_rate_evaluator.py")
    if data.get("evaluator") != rate:
        raise ValueError(f"{path}: a {data.get('evaluator')!r} report, not the {rate!r} one")
    if data.get("mode") != "run":
        raise ValueError(f"{path}: a {data.get('mode')!r} report scores nothing; a benchmark run records a run")
    if data.get("vendor") not in VENDORS:
        raise ValueError(f"{path}: vendor is {data.get('vendor')!r}, not one of {', '.join(VENDORS)}")
    if data.get("interrupted"):
        raise ValueError(f"{path}: the {rate} was interrupted")
    if rate == "complete-rate":
        summary = data.get("summary")
        lacking = [s for s in SIDES if not isinstance(summary, dict) or not isinstance(summary.get(s), dict)]
        if lacking:
            raise ValueError(f"{path}: its summary has no side {' and no side '.join(map(repr, lacking))}; "
                             f"a complete rate report holds both, {' and '.join(SIDE_NAMES[s] for s in SIDES)}")
    return data


def read_report(path, rate, commit=None):
    """Read one evaluator's report.json: (rows, meta).

    rows: a row per case it started (a case whose every run is still pending
    has none), follow_row's for the follow rate; for the complete rate a row
    per side of a case it started, complete_row's (a side missing from the
    case, or whose every run is still pending, has none). meta: the report's
    vendor, CLI version, model, commit (`revision`), runs per case (per side
    for the complete rate), start, duration, the token counts of all its
    runs, both sides' for the complete rate, whether its sources stayed
    unchanged, each case's (or side's) runs asked for,
    and, for the follow rate, its judge (transport, model) and graders: a row
    per grader of each case, (skill, case, grader, position, weight, runs,
    passes, type, config, description, votes), counting the runs that scored
    it and the runs it passed in. type and config are the grader's own, as
    the case defines it; description its file's prose at the commit; votes an
    LLM judge's, P or F each, a word per run in run order, `-` for a run with
    none. No grader's explanation or evidence is kept, nor an outcome's log,
    nor why a run was unable: each can quote a run's output.
    """
    data = load(path, rate)
    commit = commit or data.get("revision")
    judge = None
    if rate == "follow-rate":
        judge = data.get("judge") or {}
        own = SELF_JUDGE_TRANSPORT[data["vendor"]]
        if judge.get("transport") != own:
            raise ValueError(f"{path}: a {data['vendor']} follow rate judged by {judge.get('transport')!r}; "
                             f"each vendor judges itself, a {data['vendor']} one by {own!r}")
        judge = (judge.get("transport"), judge.get("model"))
    rows, graders, usage, expected, suites = [], [], [], {}, set()
    for case in data["cases"]:
        cid = str(case.get("id") or "")
        skill, _, name = cid.partition("/")
        if not skill or not name:
            raise ValueError(f"{path}: a case's id {cid!r} is not <skill>/<case>")
        if case.get("suite") is not None:
            if case["suite"] != skill or rate != "complete-rate":
                raise ValueError(f"{path}: case {cid!r} names suite {case['suite']!r}; a suite case is "
                                 "<suite>/<case>, in the complete rate alone")
            suites.add(skill)
        if rate == "complete-rate":
            for arm in SIDES:
                expected[(skill, name, arm)] = case.get("runs_per_case") or data.get("runs_per_case")
                side = case.get(arm)
                runs = (side.get("runs") if isinstance(side, dict) else None) or []
                if not runs or all(pending(r) for r in runs):
                    continue
                usage += [r.get("usage") for r in runs]
                rows.append(complete_row(skill, name, arm, runs))
            continue
        runs = case.get("runs") or []
        expected[(skill, name)] = case.get("runs_per_case") or data.get("runs_per_case")
        if runs and all(pending(r) for r in runs):
            continue
        usage += [r.get("usage") for r in runs]
        rows.append(follow_row(skill, name, runs))
        seen, votes = tally_graders(runs)
        case_dir = f"{skill}/tests/evals/{name}"
        for pos, gname in enumerate(sorted(seen)):
            g = seen[gname]
            graders.append((skill, name, gname, pos, g[0], g[1], g[2], g[3],
                            json.dumps(g[4], sort_keys=True) if g[4] else None,
                            grader_description(commit, case_dir, gname), votes.get(gname)))
    usage = [u for u in usage if isinstance(u, dict)]
    meta = {
        "vendor": data["vendor"],
        "cli_version": str(data.get("vendor_version") or ""),
        "model": data.get("model"),
        "commit": data.get("revision"),
        "runs_per_case": data.get("runs_per_case"),
        "judge": judge,
        "started_at": data.get("started_at"),
        "duration": data.get("duration_seconds") if isinstance(data.get("duration_seconds"), (int, float)) else None,
        "tokens": {k: sum(u.get(k) or 0 for u in usage) for k in TOKENS} if usage else None,
        "sources_unchanged": data.get("sources_unchanged") is not False,
        "changed": changed_trees(Path(path).parent, data.get("sources_unchanged") is not False),
        "graders": graders,
        "expected": expected,
        "suites": suites,
    }
    return rows, meta


def changed_trees(output, unchanged):
    """Which of skills/ and suites/ had a case change while an evaluator
    ran, from the source-before.json and source-after.json it wrote beside
    its report, each keyed by the evals directory's path; both, when it
    says the cases changed and those files can't tell which."""
    if unchanged:
        return set()
    try:
        before = json.loads((output / "source-before.json").read_text())
        after = json.loads((output / "source-after.json").read_text())
    except (OSError, ValueError):
        return {"skills", "suites"}
    if not (isinstance(before, dict) and isinstance(after, dict)):
        return {"skills", "suites"}
    return {key.split("/")[0] for key in set(before) | set(after) if before.get(key) != after.get(key)} \
        or {"skills", "suites"}


def write_benchmark_run(db, *, started_at, vendor, model, cli_version, commit, partial, judge,
                        follow, complete, graders, tokens, duration, concurrency, suites=(), suites_partial=False):
    """One benchmark run, its follow and complete rate rows and its graders,
    in one transaction. Returns its id."""
    for field, value in (("model", model), ("CLI version", cli_version), ("commit", commit), ("date", started_at),
                         ("judge transport", judge[0]), ("judge model", judge[1])):
        if not str(value or "").strip():
            raise ValueError(f"the benchmark run's {field} is empty")
    if vendor not in VENDORS:
        raise ValueError(f"the benchmark run's vendor {vendor!r} is not one of {', '.join(VENDORS)}")
    tokens = tokens or {}
    digest = skills_hash(commit)
    if digest is None:
        raise ValueError("the benchmark run's skills tree is unavailable locally")
    suites_digest = suites_hash(commit)
    if suites and suites_digest is None:
        raise ValueError("the benchmark run's suites tree is unavailable locally")
    # Each row's control, read from the tree just recorded, as migrate.py
    # reads a past run's: a skill's case from the skills tree, a suite's
    # from the suites tree.
    control = controls(digest, sorted({(r[0], r[1]) for r in complete if r[0] not in suites})) or {}
    control.update(controls(suites_digest, sorted({(r[0], r[1]) for r in complete if r[0] in suites})) or {})
    con = connect(db)
    try:
        with con:
            cur = con.execute(
                "INSERT INTO benchmark_runs (started_at, vendor, model, cli_version, commit_sha, partial,"
                " judge_transport, judge_model, follow_runs_per_case, complete_runs_per_case, input_tokens,"
                " cached_input_tokens, output_tokens, duration_seconds, skills_hash, concurrency, suites_hash,"
                " suites_partial) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (started_at, vendor, model, cli_version, commit, int(partial), *judge, FOLLOW_RUNS, COMPLETE_RUNS,
                 *(tokens.get(k) for k in TOKENS), duration, digest, concurrency, suites_digest, int(suites_partial)),
            )
            bid = cur.lastrowid
            con.executemany(
                "INSERT INTO complete_results (benchmark_run_id, skill, case_name, arm, runs, reached, errors,"
                " input_tokens, cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs, control,"
                " suite) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(bid, *r, control.get((r[0], r[1]), 0), r[0] if r[0] in suites else None) for r in complete])
            con.executemany(
                "INSERT INTO follow_results (benchmark_run_id, skill, case_name, runs, passes, errors, score, input_tokens,"
                " cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [(bid, *r) for r in follow])
            con.executemany(
                "INSERT INTO graders (benchmark_run_id, skill, case_name, grader, position, weight, runs, passes, type,"
                " config, description, votes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(bid, *g) for g in graders])
    finally:
        con.close()
    return bid


def cli_version(program):
    """`<program> --version` as the evaluators read it, or '' when it doesn't run."""
    try:
        r = subprocess.run([program, "--version"], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def pinned(program, want, role):
    """A problem when `program` on PATH isn't the version pins.py pins, else None."""
    got = cli_version(program)
    if got == want:
        return None
    return (f"{program} on PATH is {got or 'not a working ' + program!r}, not {want!r}, the version pinned for "
            f"{role} (evaluator/eval_runner/pins.py); measure a new version first, then move the pin")


def check_prerequisites(vendor="claude", rates=RATES):
    problems = []
    if vendor == "claude":
        missing = [t for t in ("bwrap", "socat") if not shutil.which(t)]
        problems += [f"{t} not found on PATH ({'bubblewrap' if t == 'bwrap' else t} must be installed)" for t in missing]
        if not shutil.which("claude"):
            problems.append("claude not found on PATH")
        elif (p := pinned("claude", BACKEND_VERSIONS["claude"], "Claude Code")):
            problems.append(p)
    else:
        if not shutil.which("codex"):
            problems.append("codex not found on PATH")
        else:
            if (p := pinned("codex", BACKEND_VERSIONS["codex"], "Codex")):
                problems.append(p)
            try:
                signed_in = subprocess.run(["codex", "login", "status"], capture_output=True, text=True,
                                           timeout=30).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                signed_in = False
            if not signed_in:
                problems.append("codex is not signed in (`codex login status` failed); run `codex login`")
        if not shutil.which("node"):
            problems.append("node not found on PATH (the follow rate grades a Codex run's regex and tool graders with it)")
        # Only the follow rate has a judge: Codex, on the model pins.py pins.
        if "follow-rate" in rates and not (isinstance(CODEX_JUDGE_MODEL, str) and CODEX_JUDGE_MODEL.strip()
                                           and isinstance(CODEX_JUDGE_EFFORT, str) and CODEX_JUDGE_EFFORT.strip()):
            problems.append("evaluator/eval_runner/pins.py pins no Codex judge model and effort for the follow rate's llm graders")
    if importlib.util.find_spec("yaml") is None:
        problems.append("PyYAML is not importable; the evaluators read the cases with it")
    if not shutil.which("ast-grep"):
        problems.append(f"ast-grep not found on PATH (setup-annotation-guard's evals need {AST_GREP_VERSION}; "
                        "README.md, under Benchmark, says how to install it)")
    else:
        got = cli_version("ast-grep")
        if got != f"ast-grep {AST_GREP_VERSION}":
            problems.append(f"ast-grep on PATH is {got or 'not a working ast-grep'!r}, not {AST_GREP_VERSION} "
                            "(README.md, under Benchmark, says how to install it)")
    tmp = os.environ.get("TMPDIR", "")
    if not tmp:
        problems.append("TMPDIR is not set; point it at an existing directory outside /tmp, /var/tmp and the repo")
    else:
        t = Path(tmp).resolve()
        bad = [b for b in (Path("/tmp").resolve(), Path("/var/tmp").resolve(), ROOT) if t == b or b in t.parents]
        if bad:
            problems.append(f"TMPDIR={tmp} lies under {bad[0]}; point it outside /tmp, /var/tmp and the repo")
        elif not t.is_dir():
            problems.append(f"TMPDIR={tmp} is not an existing directory")
    return problems


def dirty(db):
    """Uncommitted changes, untracked files included, the database left out."""
    try:
        rel = Path(db).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = None
    out = git("status", "--porcelain", "--untracked-files=all")
    lines = [l for l in out.splitlines() if l]
    return [l for l in lines if rel is None or l[3:] not in (rel, f'"{rel}"')]


def ask(question):
    print(question, end=" ", flush=True)
    answer = sys.stdin.readline()
    return answer.strip().lower() in ("y", "yes")


def run_evaluator(rate, args, out):
    """Run one evaluator to its end; its report.json, or die with nothing
    recorded when it failed as a whole or was interrupted."""
    output = out / rate
    # --output names a directory under TMPDIR, where out lies: bench-<id>/<rate>.
    cmd = [sys.executable, str(EVALUATOR / EVALUATORS[rate]), ".", "--vendor", args.vendor, "--output", f"{out.name}/{rate}",
           "--concurrency", str(args.concurrency), "--model", args.model]
    print(f"bench: {EVALUATORS[rate]}, output in {output}", flush=True)
    child = subprocess.Popen(cmd, cwd=ROOT)
    try:
        rc = child.wait()
    except KeyboardInterrupt:
        # The evaluator has the Ctrl-C too, and stops its runs: wait for it.
        try:
            child.wait()
        except KeyboardInterrupt:
            child.kill()
            child.wait()
        die(f"interrupted during the {rate}; nothing recorded", 130)
    report = output / "report.json"
    if rc not in (0, 1, 2):
        die(f"{EVALUATORS[rate]} exited {rc}; nothing recorded")
    if not report.is_file():
        die(f"{EVALUATORS[rate]} wrote no report.json (exit {rc}); nothing recorded")
    try:
        load(report, rate)
    except ValueError as e:
        die(f"{e}; nothing recorded")
    return report


def main(argv=None):
    p = argparse.ArgumentParser(prog="bench.py", description=__doc__.splitlines()[0],
                                epilog="Runs the complete rate, then the follow rate, and records both as one benchmark run.")
    p.add_argument("--model", required=True, help="the model under test")
    p.add_argument("--vendor", choices=VENDORS, default="claude",
                   help="claude runs Claude Code, codex runs Codex through its app-server (default claude)")
    p.add_argument("--concurrency", "-j", type=int, default=CONCURRENCY,
                   help=f"the most runs each evaluator has alive at once, 1 to 8, each run of a case (or of a side of "
                        f"one) one, recorded with the benchmark run (default {CONCURRENCY})")
    p.add_argument("--only", choices=("follow-rate", "complete-rate"),
                   help="run that evaluator alone, and record nothing: a benchmark run holds both rates")
    p.add_argument("--db", default=str(DEFAULT_DB), help="the database a benchmark run is recorded in (default site/bench.db)")
    args = p.parse_args(argv)
    if not args.model.strip():
        die("--model is empty")
    if not 1 <= args.concurrency <= 8:
        die("--concurrency must be 1 to 8")
    rates = (args.only,) if args.only else RATES
    changes = dirty(args.db)
    if changes:
        die("the working tree has uncommitted changes; commit or stash them, so the recorded commit is what ran:\n  "
            + "\n  ".join(changes))
    if not args.only:
        try:
            check_database(args.db)
        except (ValueError, sqlite3.Error) as e:
            die(str(e))
    problems = check_prerequisites(args.vendor, rates)
    if problems:
        die("missing prerequisites, nothing run:\n  " + "\n  ".join(problems))

    skills = skills_with_evals()
    suites = suites_with_evals()
    cases = [(s, c) for s, cs in skills.items() for c in cs]
    if not cases:
        die("no skill under skills/ has eval cases")
    controls_only = [why for why in map(_check_evals().all_controls, (ROOT / "skills" / s for s in skills)) if why]
    if controls_only:
        die("a skill whose outcome cases are all controls measures nothing it adds; nothing run or recorded:\n  "
            + "\n  ".join(controls_only))
    for name, c in skills.items():
        print(f"bench: {name}: {len(c)} cases")
    for name, c in suites.items():
        print(f"bench: suite {name}: {len(c)} cases")
    outcome = [(s, c) for s, c in cases if has_outcome(s, c)] + \
        [(s, c) for s, cs in suites.items() for c in cs if has_outcome(s, c, "suites")]
    # What each rate is run on, its runs counted by RUNS: the complete rate each side
    # of each case with an outcome check, a skill's or a suite's, the follow
    # rate each skill's case.
    selected = {"complete-rate": [(s, c, arm) for s, c in outcome for arm in SIDES], "follow-rate": cases}
    parts = {"complete-rate": f"complete rate {len(outcome)} cases with an outcome check x {len(SIDES)} sides "
                              f"x {COMPLETE_RUNS} runs",
             "follow-rate": f"follow rate {len(cases)} cases x {FOLLOW_RUNS} runs"}
    billed = sum(len(selected[r]) * RUNS[r] for r in rates)
    label = {"claude": "Claude Code", "codex": "Codex"}[args.vendor]
    if not ask(f"bench: {len(skills)} skills{f', {len(suites)} suites' if suites else ''}, {' + '.join(parts[r] for r in rates)} = {billed} billed runs on "
               f"{label} {args.model}, {args.concurrency} at once"
               f"{'; recording nothing' if args.only else ''}. Run them? [y/N]"):
        die("not run; nothing recorded")

    commit = git("rev-parse", "HEAD").strip()
    out = Path(tempfile.mkdtemp(prefix="bench-", dir=os.environ["TMPDIR"]))
    print(f"bench: {label} {args.model}, commit {commit}, output in {out}")
    reports = {rate: run_evaluator(rate, args, out) for rate in rates}
    if args.only:
        print(f"bench: --only {args.only}: its report is {reports[args.only]}; nothing recorded")
        return 0

    read = {}
    for rate in RATES:
        try:
            read[rate] = read_report(reports[rate], rate, commit)
        except ValueError as e:
            die(f"{e}; nothing recorded")
        meta = read[rate][1]
        for key, want in (("vendor", args.vendor), ("model", args.model), ("commit", commit), ("runs_per_case", RUNS[rate])):
            if meta[key] != want:
                die(f"the {rate}'s report says {key} {meta[key]!r}, not {want!r}; nothing recorded")
    (complete, cmeta), (follow, fmeta) = read["complete-rate"], read["follow-rate"]
    if cmeta["cli_version"] != fmeta["cli_version"]:
        die(f"the two reports ran on {cmeta['cli_version']!r} and {fmeta['cli_version']!r}; nothing recorded")
    # A suite's shortfall marks suites_partial, a skill's partial: the
    # skill report and the suite area each read their own.
    partial = suites_partial = False
    suite_names = set(suites) | cmeta["suites"]
    for rate, rows, meta in (("complete-rate", complete, cmeta), ("follow-rate", follow, fmeta)):
        # A complete rate row is a side's: its key holds the arm, and its
        # runs and errors come one column later.
        width = 3 if rate == "complete-rate" else 2
        got = {r[:width]: r for r in rows}

        def name(key):
            return f"{key[0]}/{key[1]}" + (f" {SIDE_NAMES[key[2]]}" if len(key) > 2 else "")
        for key in sorted(set(selected[rate]) - set(got)):
            print(f"bench: {rate}: no result for {name(key)}", file=sys.stderr)
            if key[0] in suite_names:
                suites_partial = True
            else:
                partial = True
        for key, r in sorted(got.items()):
            runs, errors = r[width], r[width + 2]
            if runs < RUNS[rate] or errors:
                print(f"bench: {rate}: {name(key)}: {runs} of {RUNS[rate]} runs, {errors} with an error", file=sys.stderr)
                if key[0] in suite_names:
                    suites_partial = True
                else:
                    partial = True
        for tree in sorted(meta["changed"]):
            print(f"bench: {rate}: the cases under {tree}/ changed while they ran", file=sys.stderr)
            if tree == "suites":
                suites_partial = True
            else:
                partial = True
    tokens = [m["tokens"] for m in (cmeta, fmeta) if m["tokens"]]
    durations = [m["duration"] for m in (cmeta, fmeta)]
    try:
        bid = write_benchmark_run(
            args.db, started_at=cmeta["started_at"] or now_iso(), vendor=args.vendor, model=args.model,
            cli_version=cmeta["cli_version"], commit=commit, partial=partial, judge=fmeta["judge"],
            follow=follow, complete=complete, graders=fmeta["graders"],
            tokens={k: sum(t[k] for t in tokens) for k in TOKENS} if tokens else None,
            duration=sum(durations) if None not in durations else None, concurrency=args.concurrency,
            suites=suite_names, suites_partial=suites_partial)
    except (ValueError, sqlite3.Error) as e:
        die(f"{e}; nothing recorded")
    print(f"bench: benchmark run {bid}: {len(complete)} of {len(selected['complete-rate'])} complete rate case sides, "
          f"{len(follow)} of "
          f"{len(cases)} follow rate cases{' (partial)' if partial else ''}"
          f"{' (suites partial)' if suites_partial else ''} -> {args.db}")
    print(f"bench: commit {Path(args.db).name} and push to publish it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
