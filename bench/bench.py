#!/usr/bin/env python3
"""Run a benchmark period of every skill's behaviour evals, and record it in SQLite.

    python3 bench/bench.py period --model <id> [--vendor claude|codex] [--concurrency <n>]
                                  [--ablation none|with-without] [--db <path>]
    python3 bench/bench.py ingest --db <path> [--vendor <v>] [--model <id>] [--claude-version <text>]
                                  [--commit <sha>] [--runs-per-case <n>] [--partial]
                                  [--started-at <iso>] <report.json>...
    python3 bench/bench.py init [--db <path>]

`period` is the one command for a period, on Claude Code (`--vendor claude`,
the default) or Codex (`--vendor codex`). It:

  1. refuses a working tree with uncommitted changes, the database left out,
     so the commit it records is the one that ran;
  2. checks the prerequisites, before any billed run: the vendor's CLI on
     PATH at the version evals.py pins (eval_runner/pins.py); for Claude Code,
     `bubblewrap` (bwrap) and `socat` for its sandbox; for Codex, `codex`
     signed in, which also judges its llm graders, and `node` for its
     regex and tool graders; for both, PyYAML, a TMPDIR that is set and
     lies outside /tmp, /var/tmp and the repo, and `ast-grep` 0.39.5 on PATH,
     which setup-annotation-guard's evals need and can't install inside the
     sandbox;
  3. finds every skill with evals: skills/<name>/tests/evals/, its cases the
     directories there other than results, mocks and benchmarks;
  4. prints the number of billed runs, cases x RUNS, twice that with
     --ablation with-without, and asks yes or no;
  5. runs `evals.py skills --backend <vendor>` once, from the repo root, its
     --output a directory under TMPDIR, with --runs RUNS, --model,
     --concurrency (default CONCURRENCY, 1 to 8), --judge-profile native and
     --ablation: none, the default, runs each case with its skill only;
     with-without runs it a second time without, the baseline, and the
     database keeps both arms. Each vendor judges itself: a Codex period's
     llm graders are judged by Codex on the judge model pins.py pins,
     --judge-transport codex; a Claude period keeps evals.py's native judge;
  6. writes one period, with its vendor, judge, token counts and duration,
     one result row per case, and one row per grader of each case, with how
     many runs it passed in, into the database.

evals.py exiting 1 (a failed case) or 2 (a run it could not score) does not
stop the period: what its report.json holds is recorded. A case missing from
it, a case with fewer runs than asked for, or a run evals.py records as
`unable`, counted as an error, makes the period partial: it is recorded all
the same, marked so. A case's score is the mean of its runs that were scored,
none when none was.

`ingest` writes one period from evals.py report.json files that already
exist, and runs no eval: the vendor, CLI version, model, commit and runs per
case are the report's, and a command-line value that disagrees is refused.
The offline test (bench.test.sh) feeds it samples. `init` creates an empty
database with the schema.

Only scores and the period's fields go in the database: no transcript,
reply, prompt, grader explanation, evidence or the reason a run was unable.
The repo is public.
"""

import argparse
import datetime
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eval_runner.pins import BACKEND_VERSIONS, SELF_JUDGE_TRANSPORT  # noqa: E402

DEFAULT_DB = ROOT / "site" / "bench.db"
RUNS = 3
CONCURRENCY = 4
NOT_CASES = {"results", "mocks", "benchmarks"}
VENDORS = ("claude", "codex")
# The ast-grep setup-annotation-guard's evals need on PATH: the version its
# tests/requirements.txt pins by hash. Without it the skill stops at its
# install step, and the period would score the environment, not the skill.
AST_GREP_VERSION = "0.39.5"

SCHEMA = """
CREATE TABLE IF NOT EXISTS periods (
  id INTEGER PRIMARY KEY,
  started_at TEXT NOT NULL,
  model TEXT NOT NULL,
  claude_version TEXT NOT NULL,
  commit_sha TEXT NOT NULL,
  runs_per_case INTEGER NOT NULL,
  partial INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL,
  duration_seconds REAL,
  ablation TEXT NOT NULL DEFAULT 'none',
  vendor TEXT NOT NULL DEFAULT 'claude',
  judge_profile TEXT,
  judge_transport TEXT,
  judge_model TEXT,
  input_tokens INTEGER,
  cached_input_tokens INTEGER,
  output_tokens INTEGER
);
CREATE TABLE IF NOT EXISTS results (
  period_id INTEGER NOT NULL REFERENCES periods(id),
  skill TEXT NOT NULL,
  case_name TEXT NOT NULL,
  runs INTEGER NOT NULL,
  passes INTEGER NOT NULL,
  errors INTEGER NOT NULL,
  score REAL,
  runs_without INTEGER,
  passes_without INTEGER,
  errors_without INTEGER,
  score_without REAL,
  PRIMARY KEY (period_id, skill, case_name)
);
CREATE TABLE IF NOT EXISTS graders (
  period_id INTEGER NOT NULL REFERENCES periods(id),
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
  with_only INTEGER,
  runs_without INTEGER,
  passes_without INTEGER,
  votes_without TEXT,
  PRIMARY KEY (period_id, skill, case_name, grader)
);
"""
# Columns added after a table was first written, for older databases. A
# period written before `vendor` was Claude Code's: the only vendor then.
ADDED_COLUMNS = {
    "periods": (("ablation", "TEXT NOT NULL DEFAULT 'none'"), ("vendor", "TEXT NOT NULL DEFAULT 'claude'"),
                ("judge_profile", "TEXT"), ("judge_transport", "TEXT"), ("judge_model", "TEXT"),
                ("input_tokens", "INTEGER"), ("cached_input_tokens", "INTEGER"), ("output_tokens", "INTEGER")),
    "results": (("runs_without", "INTEGER"), ("passes_without", "INTEGER"), ("errors_without", "INTEGER"),
                ("score_without", "REAL")),
    "graders": (("type", "TEXT"), ("config", "TEXT"), ("description", "TEXT"), ("votes", "TEXT"),
                ("with_only", "INTEGER"), ("runs_without", "INTEGER"), ("passes_without", "INTEGER"),
                ("votes_without", "TEXT")),
}
ABLATIONS = ("none", "with-without")
TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")


def die(msg, code=1):
    print(f"bench: {msg}", file=sys.stderr)
    sys.exit(code)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def connect(db):
    db = Path(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    for table, cols in ADDED_COLUMNS.items():
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        for col, decl in cols:
            if have and col not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    con.executescript(SCHEMA)
    con.commit()
    return con


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def skills_with_evals():
    """{skill: [case, ...]} for each skills/<name>/tests/evals/ that holds a case."""
    found = {}
    for evals in sorted((ROOT / "skills").glob("*/tests/evals")):
        cases = sorted(p.name for p in evals.iterdir() if p.is_dir() and p.name not in NOT_CASES)
        if cases:
            found[evals.parent.parent.name] = cases
    return found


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
    """A run evals.py never started: every judgment still `not_run`."""
    js = run.get("judgments") or []
    return run.get("status") == "unable" and bool(js) and all(j.get("category") == "not_run" for j in js)


def votes_of(j):
    """An LLM judge's votes on one judgment: evals.py's own (Codex), else the
    native evaluator's (Claude Code)."""
    v = j.get("votes")
    if not isinstance(v, list):
        v = ((j.get("evidence") or {}).get("native") or {}).get("judgeVotes")
    return v if isinstance(v, list) and v and all(type(x) is bool for x in v) else None


def tally_graders(runs):
    """{grader: [weight, runs, passes, with_only, type, config]} and its votes, for one arm's runs.

    A judgment counts in the runs that scored it: evaluated, or an indicator,
    a with-only grader, that has a verdict. An unable one counts in neither.
    """
    seen, votes = {}, {}
    for i, run in enumerate(runs):
        for j in (run.get("judgments") or []) + (run.get("indicators") or []):
            name = j.get("name")
            if not name:
                continue
            cfg = j.get("config") or {}
            if name not in seen:
                w = cfg.get("weight", 1)
                seen[name] = [float(w) if isinstance(w, (int, float)) else 1.0, 0, 0, 0, cfg.get("type"),
                              {k: v for k, v in cfg.items() if k not in ("type", "weight")}]
            g = seen[name]
            g[3] = int(g[3] or j.get("status") == "indicator")
            if j.get("status") in ("evaluated", "indicator") and type(j.get("passed")) is bool:
                g[1] += 1
                g[2] += j["passed"]
            jv = votes_of(j)
            if jv:
                votes.setdefault(name, ["-"] * len(runs))[i] = "".join("P" if v else "F" for v in jv)
    return seen, {k: " ".join(v) for k, v in votes.items()}


def count(runs):
    """(runs, passes, errors, score) of one arm: an `unable` run is an error,
    and the score is the mean of the runs that were scored, None with none."""
    scores = [r["score"] for r in runs if isinstance(r.get("score"), (int, float)) and r.get("status") != "unable"]
    return (len(runs), sum(1 for r in runs if r.get("status") == "passed"),
            sum(1 for r in runs if r.get("status") == "unable"),
            sum(scores) / len(scores) if scores else None)


def read_report(path, commit=None):
    """Read one evals.py report.json, run with --ablation none or with-without.

    Returns (rows, meta). A row per case: (skill, case, runs, passes, errors,
    score, runs_without, passes_without, errors_without, score_without), the
    last four None under --ablation none. A case evals.py never started, every
    run still pending, has none. meta: the report's vendor (`backend`), CLI
    version (`backend_version`), model, commit (`revision`), runs per case
    (`repetitions`), ablation, judge (profile, transport, model), start, its
    duration, the token counts of all its runs, whether its sources stayed
    unchanged, and graders: a row per grader of each case, (skill, case,
    grader, position, weight, runs, passes, type, config, description, votes,
    with_only, runs_without, passes_without, votes_without), counting the runs
    that scored it and the runs it passed in, in each arm. type and config
    are the grader's own, as the case defines it; description its file's
    prose at the commit; votes an LLM judge's, P or F each, a word per run in
    run order, `-` for a run with none; with_only 1 for a grader counted,
    under with-without, as a sign the skill fired rather than in the score.
    No grader's explanation or evidence is kept, nor why a run was unable:
    each can quote a run's output.
    """
    try:
        data = json.loads(Path(path).read_text())
    except json.JSONDecodeError as e:
        raise ValueError(f"{path}: not JSON ({e})")
    if not isinstance(data, dict) or data.get("schema_version") != 1 or "backend" not in data \
            or not isinstance(data.get("cases"), list):
        raise ValueError(f"{path}: not an evals.py report.json (a `claude plugin eval --json` file is no longer read)")
    if data.get("mode") != "run":
        raise ValueError(f"{path}: a {data.get('mode')!r} report scores nothing; a period records a run")
    if data["backend"] not in VENDORS:
        raise ValueError(f"{path}: backend is {data['backend']!r}, not one of {', '.join(VENDORS)}")
    ablation = data.get("ablation", "none")
    if ablation not in ABLATIONS:
        raise ValueError(f"{path}: ablation is {ablation!r}; a period runs with --ablation none or with-without")
    baseline = ablation == "with-without"
    model = data.get("model")
    if not model:
        ran = {r.get("execution_model") for c in data["cases"] for r in c.get("runs") or [] if r.get("execution_model")}
        model = ran.pop() if len(ran) == 1 else None
    judge = data.get("judge") or {}
    # Each vendor judges itself: Claude Code by `claude plugin eval`'s own
    # judge, Codex by Codex on its pinned judge model, both the native profile.
    own = SELF_JUDGE_TRANSPORT[data["backend"]]
    if (judge.get("profile"), judge.get("transport")) != ("native", own):
        raise ValueError(f"{path}: a {data['backend']} report judged by {judge.get('transport')!r} "
                         f"({judge.get('profile')!r} profile); a {data['backend']} period is judged by "
                         f"{own!r}, the native profile: each vendor judges itself")
    # A grader's prose is read at the commit the report ran at.
    commit = commit or data.get("revision")
    rows, graders, usage = [], [], []
    for case in data["cases"]:
        cid = str(case.get("id") or "")
        skill, _, name = cid.partition("/")
        if not skill or not name:
            raise ValueError(f"{path}: a case's id {cid!r} is not <skill>/<case>")
        runs = case.get("runs") or []
        without = case.get("runs_without") or [] if baseline else []
        if baseline and len(without) != len(runs):
            raise ValueError(f"{path}: {cid} has {len(runs)} runs with the skill and {len(without)} without")
        if runs and all(pending(r) for r in runs):
            continue
        rows.append((skill, name, *count(runs), *(count(without) if baseline else (None,) * 4)))
        usage += [r.get("usage") for r in runs + without]
        seen, votes = tally_graders(runs)
        seen_w, votes_w = tally_graders(without) if baseline else ({}, {})
        names = sorted(set(seen) | set(seen_w))
        case_dir = f"{skill}/tests/evals/{name}"
        for pos, gname in enumerate(names):
            g = seen.get(gname) or [*seen_w[gname][:1], 0, 0, *seen_w[gname][3:]]
            w = seen_w.get(gname)
            graders.append((
                skill, name, gname, pos, g[0], g[1], g[2], g[4],
                json.dumps(g[5], sort_keys=True) if g[5] else None,
                grader_description(commit, case_dir, gname),
                votes.get(gname),
                max(g[3], w[3] if w else 0) if baseline else None,
                (w[1] if w else 0) if baseline else None,
                (w[2] if w else 0) if baseline else None,
                votes_w.get(gname),
            ))
    usage = [u for u in usage if isinstance(u, dict)]
    meta = {
        "vendor": data["backend"],
        "cli_version": str(data.get("backend_version") or ""),
        "model": model,
        "commit": data.get("revision"),
        "runs_per_case": data.get("repetitions"),
        "ablation": ablation,
        "judge": (judge.get("profile"), judge.get("transport"), judge.get("model")),
        "started_at": data.get("started_at"),
        "duration": data.get("duration_seconds") if isinstance(data.get("duration_seconds"), (int, float)) else None,
        "tokens": {k: sum(u.get(k) or 0 for u in usage) for k in TOKENS} if usage else None,
        "sources_unchanged": data.get("sources_unchanged") is not False,
        "graders": graders,
    }
    return rows, meta


def write_period(db, *, started_at, model, claude_version, commit, runs_per_case, partial, rows, duration,
                 graders=(), ablation="none", vendor="claude", judge=(None, None, None), tokens=None, cost=None):
    for field, value in (("model", model), ("CLI version", claude_version), ("commit", commit), ("date", started_at)):
        if not str(value or "").strip():
            raise ValueError(f"the period's {field} is empty")
    if vendor not in VENDORS:
        raise ValueError(f"the period's vendor {vendor!r} is not one of {', '.join(VENDORS)}")
    if not runs_per_case or runs_per_case < 1:
        raise ValueError("runs per case must be at least 1")
    tokens = tokens or {}
    con = connect(db)
    try:
        with con:
            cur = con.execute(
                "INSERT INTO periods (started_at, model, claude_version, commit_sha, runs_per_case, partial, cost_usd,"
                " duration_seconds, ablation, vendor, judge_profile, judge_transport, judge_model, input_tokens,"
                " cached_input_tokens, output_tokens) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (started_at, model, claude_version, commit, runs_per_case, int(partial), cost, duration, ablation,
                 vendor, *judge, *(tokens.get(k) for k in TOKENS)),
            )
            pid = cur.lastrowid
            con.executemany(
                "INSERT INTO results (period_id, skill, case_name, runs, passes, errors, score, runs_without,"
                " passes_without, errors_without, score_without) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(pid, *r) for r in rows],
            )
            con.executemany(
                "INSERT INTO graders (period_id, skill, case_name, grader, position, weight, runs, passes, type,"
                " config, description, votes, with_only, runs_without, passes_without, votes_without)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(pid, *g) for g in graders],
            )
    finally:
        con.close()
    return pid


# What every report of one period has to agree on, and the meta key it is under.
AGREE = (("vendor", "vendor"), ("CLI version", "cli_version"), ("model", "model"), ("commit", "commit"),
         ("runs per case", "runs_per_case"), ("ablation", "ablation"), ("judge", "judge"))


def read_reports(files, commit=None):
    """One period from several report.json files: its rows, graders and fields.

    Every file has to name the same vendor, CLI version, model, commit, runs
    per case, ablation and judge: one period has one of each. A file that
    can't be read or disagrees raises ValueError, and nothing is recorded.
    """
    rows, graders, durations, tokens, first, unchanged = [], [], [], [], None, True
    for f in files:
        try:
            r, meta = read_report(f, commit)
        except OSError as e:
            raise ValueError(f"{f}: {e.strerror or e}")
        if first is None:
            first = meta
        for label, key in AGREE:
            if meta[key] != first[key]:
                raise ValueError(f"{f}: {label} is {meta[key]!r}, the period's {first[key]!r}")
        rows += r
        graders += meta["graders"]
        durations.append(meta["duration"])
        if meta["tokens"]:
            tokens.append(meta["tokens"])
        unchanged = unchanged and meta["sources_unchanged"]
    seen = set()
    for r in rows:
        if (r[0], r[1]) in seen:
            raise ValueError(f"{r[0]}/{r[1]} is in more than one report")
        seen.add((r[0], r[1]))
    return {**first, "rows": rows, "graders": graders,
            "duration": sum(durations) if durations and None not in durations else None,
            "tokens": {k: sum(t[k] for t in tokens) for k in TOKENS} if tokens else None,
            "sources_unchanged": unchanged}


def short_runs(row, runs):
    """Whether a result row has fewer runs than asked for, or an error, in either arm."""
    with_short = row[2] < runs or row[4]
    without_short = row[6] is not None and (row[6] < runs or row[8])
    return bool(with_short or without_short)


def cmd_init(args):
    connect(args.db).close()
    print(f"bench: {args.db} ready")


def cmd_ingest(args):
    if args.commit is not None and not args.commit.strip():
        die("--commit is empty; nothing recorded")
    try:
        period = read_reports(args.json, args.commit)
    except ValueError as e:
        die(f"{e}; nothing recorded")
    # The report says what ran: a value given here may only agree with it.
    for flag, given, key in (("--vendor", args.vendor, "vendor"), ("--model", args.model, "model"),
                             ("--claude-version", args.claude_version, "cli_version"), ("--commit", args.commit, "commit"),
                             ("--runs-per-case", args.runs_per_case, "runs_per_case")):
        if given is not None and given != period[key]:
            die(f"{flag} {given!r} disagrees with the report's {period[key]!r}; nothing recorded")
    rows = period["rows"]
    partial = args.partial or not period["sources_unchanged"] or any(short_runs(r, period["runs_per_case"] or 0) for r in rows)
    try:
        pid = write_period(
            args.db, started_at=args.started_at or period["started_at"] or now_iso(), model=period["model"],
            claude_version=period["cli_version"], commit=period["commit"], runs_per_case=period["runs_per_case"],
            partial=partial, rows=rows, duration=period["duration"], graders=period["graders"],
            ablation=period["ablation"], vendor=period["vendor"], judge=period["judge"], tokens=period["tokens"],
        )
    except (ValueError, sqlite3.Error) as e:
        die(str(e))
    print(f"bench: period {pid}: {period['vendor']} {period['model']}, {len(rows)} cases"
          f"{' (partial)' if partial else ''} -> {args.db}")


def cli_version(program):
    """`<program> --version` as evals.py reads it, or '' when it doesn't run."""
    try:
        r = subprocess.run([program, "--version"], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def pinned(program, want, role):
    """A problem when `program` on PATH isn't the version evals.py pins, else None."""
    got = cli_version(program)
    if got == want:
        return None
    return (f"{program} on PATH is {got or 'not a working ' + program!r}, not {want!r}, the version evals.py pins for "
            f"{role} (eval_runner/pins.py); measure a new version in evals.py first, then move the pin")


def check_prerequisites(vendor="claude"):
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
            problems.append("node not found on PATH (evals.py grades a Codex run's regex and tool graders with it)")
    if importlib.util.find_spec("yaml") is None:
        problems.append("PyYAML is not importable; evals.py reads the cases with it")
    if not shutil.which("ast-grep"):
        problems.append(f"ast-grep not found on PATH (setup-annotation-guard's evals need {AST_GREP_VERSION}; "
                        "CLAUDE.md, under Layout, says how to install it)")
    else:
        got = cli_version("ast-grep")
        if got != f"ast-grep {AST_GREP_VERSION}":
            problems.append(f"ast-grep on PATH is {got or 'not a working ast-grep'!r}, not {AST_GREP_VERSION} "
                            "(CLAUDE.md, under Layout, says how to install it)")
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


def cmd_period(args):
    if not args.model.strip():
        die("--model is empty")
    if not 1 <= args.concurrency <= 8:
        die("--concurrency must be 1 to 8")
    changes = dirty(args.db)
    if changes:
        die("the working tree has uncommitted changes; commit or stash them, so the recorded commit is what ran:\n  "
            + "\n  ".join(changes))
    problems = check_prerequisites(args.vendor)
    if problems:
        die("missing prerequisites, nothing run:\n  " + "\n  ".join(problems))

    skills = skills_with_evals()
    cases = sum(len(c) for c in skills.values())
    if not cases:
        die("no skill under skills/ has eval cases")
    for name, c in skills.items():
        print(f"bench: {name}: {len(c)} cases")
    arms = 2 if args.ablation == "with-without" else 1
    billed = cases * RUNS * arms
    per = f"{RUNS} runs" + (" x 2 arms, with and without the skill" if arms == 2 else "")
    label = {"claude": "Claude Code", "codex": "Codex"}[args.vendor]
    if not ask(f"bench: {len(skills)} skills, {cases} cases x {per} = {billed} billed runs on {label} {args.model}, "
               f"{args.concurrency} at once. Run them? [y/N]"):
        die("not run; nothing recorded")

    commit = git("rev-parse", "HEAD").strip()
    out = Path(tempfile.mkdtemp(prefix="bench-", dir=os.environ["TMPDIR"]))
    report = out / "evals" / "report.json"
    print(f"bench: period on {label} {args.model}, commit {commit}, output in {out}")
    cmd = [sys.executable, str(ROOT / "evals.py"), "skills", "--backend", args.vendor, "--output", str(out / "evals"),
           "--runs", str(RUNS), "--concurrency", str(args.concurrency), "--model", args.model,
           "--judge-profile", "native", "--ablation", args.ablation]
    if args.vendor == "codex":
        # Each vendor judges itself: Codex, on its pinned judge model.
        cmd += ["--judge-transport", "codex"]
    interrupted = False
    child = subprocess.Popen(cmd, cwd=ROOT)
    try:
        rc = child.wait()
    except KeyboardInterrupt:
        # evals.py has the Ctrl-C too: it records the cases it was running as
        # interrupted. Wait for it to write its report, then record that.
        interrupted = True
        print("\nbench: interrupted; recording what finished as partial", file=sys.stderr)
        try:
            rc = child.wait()
        except KeyboardInterrupt:
            child.kill()
            rc = child.wait()
    if not report.is_file():
        die(f"evals.py wrote no report.json (exit {rc}); nothing recorded")
    try:
        period = read_reports([report], commit)
    except ValueError as e:
        die(f"{e}; nothing recorded")
    expect = {"vendor": args.vendor, "model": args.model, "commit": commit, "runs_per_case": RUNS, "ablation": args.ablation}
    for key, want in expect.items():
        if period[key] != want:
            die(f"evals.py's report says {key} {period[key]!r}, not {want!r}; nothing recorded")
    if rc not in (0, 1, 2):
        print(f"bench: evals.py exited {rc}", file=sys.stderr)
    rows = period["rows"]
    got = {(r[0], r[1]) for r in rows}
    expected = {(s, c) for s, cs in skills.items() for c in cs}
    missing = sorted(expected - got)
    for s, c in missing:
        print(f"bench: no result for {s}/{c}", file=sys.stderr)
    short = [r for r in rows if short_runs(r, RUNS)]
    for r in short:
        print(f"bench: {r[0]}/{r[1]}: {r[2]} of {RUNS} runs, {r[4]} with an error"
              + (f"; without the skill {r[6]} of {RUNS}, {r[8]} with an error" if r[6] is not None else ""), file=sys.stderr)
    if not period["sources_unchanged"]:
        print("bench: evals.py found the cases changed while they ran", file=sys.stderr)
    partial = interrupted or rc not in (0, 1, 2) or bool(missing) or bool(short) or not period["sources_unchanged"]
    try:
        pid = write_period(
            args.db, started_at=period["started_at"] or now_iso(), model=args.model, claude_version=period["cli_version"],
            commit=commit, runs_per_case=RUNS, partial=partial, rows=rows, duration=period["duration"],
            graders=period["graders"], ablation=period["ablation"], vendor=args.vendor, judge=period["judge"],
            tokens=period["tokens"],
        )
    except (ValueError, sqlite3.Error) as e:
        die(str(e))
    print(f"bench: period {pid}: {len(rows)} of {len(expected)} cases{' (partial)' if partial else ''} -> {args.db}")
    print(f"bench: commit {Path(args.db).name} and push to publish it")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="bench.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("period", help="run every skill's evals through evals.py and record one period")
    sp.add_argument("--model", required=True)
    sp.add_argument("--vendor", choices=VENDORS, default="claude",
                    help="claude runs Claude Code, codex runs Codex through its app-server")
    sp.add_argument("--concurrency", "-j", type=int, default=CONCURRENCY)
    sp.add_argument("--ablation", choices=ABLATIONS, default="none",
                    help="with-without also runs every case without the skill, for a baseline: twice the runs")
    sp.add_argument("--db", default=str(DEFAULT_DB))
    sp.set_defaults(fn=cmd_period)

    si = sub.add_parser("ingest", help="record one period from existing evals.py report.json files; runs nothing")
    si.add_argument("--db", required=True)
    si.add_argument("--vendor", choices=VENDORS, help="checked against the report's backend")
    si.add_argument("--model", help="checked against the report's model")
    si.add_argument("--claude-version", help="checked against the report's backend_version, for either vendor")
    si.add_argument("--commit", help="checked against the report's revision")
    si.add_argument("--runs-per-case", type=int, help="checked against the report's repetitions")
    si.add_argument("--started-at")
    si.add_argument("--partial", action="store_true")
    si.add_argument("json", nargs="+", metavar="report.json")
    si.set_defaults(fn=cmd_ingest)

    sn = sub.add_parser("init", help="create an empty database")
    sn.add_argument("--db", default=str(DEFAULT_DB))
    sn.set_defaults(fn=cmd_init)

    args = p.parse_args(argv)
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
