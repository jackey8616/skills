#!/usr/bin/env python3
"""Run a benchmark period of every skill's behaviour evals, and record it in SQLite.

    python3 bench/bench.py period --model <id> [--concurrency <n>] [--ablation none|with-without]
                                  [--db <path>]
    python3 bench/bench.py ingest --db <path> --model <id> --claude-version <text>
                                  --commit <sha> --runs-per-case <n> [--partial]
                                  [--started-at <iso>] <eval.json>...
    python3 bench/bench.py init [--db <path>]

`period` is the one command for a period. It:

  1. refuses a working tree with uncommitted changes, the database left out,
     so the commit it records is the one that ran;
  2. checks the prerequisites: `claude` on PATH; for the sandbox,
     `bubblewrap` (bwrap), `socat`, and a TMPDIR that is set and lies
     outside /tmp, /var/tmp and the repo; and `ast-grep` 0.39.5 on PATH,
     which setup-annotation-guard's evals need and can't install inside the
     sandbox;
  3. finds every skill with evals: skills/<name>/tests/evals/, its cases the
     directories there other than results, mocks and benchmarks;
  4. prints the number of billed runs, cases x RUNS, twice that with
     --ablation with-without, and asks yes or no;
  5. runs `claude plugin eval` once per skill from the repo root, against
     skills/ with --eval-dir <name>/tests/evals, the flags of skills-audit's
     section 8, its --json and --report written to a directory under TMPDIR,
     up to --concurrency runs at once (default CONCURRENCY, 1 to 8), passed to
     the CLI as its own --concurrency, which keeps case order in its results,
     and --ablation: none, the default, runs each case with its skill only;
     with-without runs it a second time without, the baseline, and the
     database keeps both arms;
  6. writes one period, one result row per case, and one row per grader of
     each case, with how many runs it passed in, into the database.

A run that fails partway, an eval that exits with no usable --json, a case
missing from it, a case with fewer runs than asked for or a run with an
error, makes the period partial: it is recorded all the same, marked so.

`ingest` writes one period from --json files that already exist, and runs no
eval. The offline test (bench.test.sh) feeds it a sample. `init` creates an
empty database with the schema.

Only scores and the period's fields go in the database: no transcript,
reply, prompt or run output. The repo is public.
"""

import argparse
import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "site" / "bench.db"
RUNS = 3
CONCURRENCY = 4
NOT_CASES = {"results", "mocks", "benchmarks"}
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
  ablation TEXT NOT NULL DEFAULT 'none'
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
# Columns added after a table was first written, for older databases.
ADDED_COLUMNS = {
    "periods": (("ablation", "TEXT NOT NULL DEFAULT 'none'"),),
    "results": (("runs_without", "INTEGER"), ("passes_without", "INTEGER"), ("errors_without", "INTEGER"),
                ("score_without", "REAL")),
    "graders": (("type", "TEXT"), ("config", "TEXT"), ("description", "TEXT"), ("votes", "TEXT"),
                ("with_only", "INTEGER"), ("runs_without", "INTEGER"), ("passes_without", "INTEGER"),
                ("votes_without", "TEXT")),
}
ABLATIONS = ("none", "with-without")


def die(msg, code=1):
    print(f"bench: {msg}", file=sys.stderr)
    sys.exit(code)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def connect(db):
    db = Path(db)
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    for table, cols in ADDED_COLUMNS.items():
        have = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        for col, decl in cols:
            if col not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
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

    case_dir is the case's `dir` in the --json, relative to skills/. None
    when there is no commit, or no such file in it.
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


def tally_graders(runs):
    """{grader: [position, weight, runs, passes, with_only]} and its votes, for one arm's runs."""
    seen, votes = {}, {}
    for i, run in enumerate(runs):
        for g in run.get("graders") or []:
            gname = g.get("name")
            if not gname or g.get("scored") is False:
                continue
            if gname not in seen:
                w = g.get("weight")
                seen[gname] = [len(seen), float(w) if isinstance(w, (int, float)) else 1.0, 0, 0, int(g.get("withOnly") is True)]
            seen[gname][2] += 1
            seen[gname][3] += g.get("passed") is True
            jv = g.get("judgeVotes")
            if isinstance(jv, list) and jv:
                votes.setdefault(gname, ["-"] * len(runs))[i] = "".join("P" if v is True else "F" for v in jv)
    return seen, {k: " ".join(v) for k, v in votes.items()}


def read_eval_json(path, skill=None, commit=None):
    """Read one `claude plugin eval --json` file, run with --ablation none or with-without.

    Returns (rows, meta). A row per case: (skill, case, runs, passes, errors,
    score, runs_without, passes_without, errors_without, score_without), the
    last four None under --ablation none. meta: the file's ablation, partial
    flag, cost, duration and graders: a row per grader of each case, (skill,
    case, grader, position, weight, runs, passes, type, config, description,
    votes, with_only, runs_without, passes_without, votes_without), counting
    the runs that scored it and the runs it passed in, in each arm. type and
    config are the grader's own, as the case defines it; description its
    file's prose at the commit; votes an LLM judge's, P or F each, a word per
    run in run order, `-` for a run with none; with_only 1 for a grader the
    CLI counts, under with-without, as a sign the skill fired rather than in
    the score. No grader's explanation or evidence is kept: either can quote
    a run's output. A case's skill is the first part of its `dir`, else the
    skill the eval was run for.
    """
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise ValueError(f"{path}: no cases list; not a `claude plugin eval --json` file")
    ablation = (data.get("suite") or {}).get("ablation")
    if ablation not in ABLATIONS:
        raise ValueError(f"{path}: ablation is {ablation!r}; a period runs with --ablation none or with-without")
    baseline = ablation == "with-without"
    num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    rows, graders = [], []
    for case in data["cases"]:
        name = case.get("name")
        if not name:
            raise ValueError(f"{path}: a case has no name")
        parts = str(case.get("dir") or "").split("/")
        case_skill = parts[0] if len(parts) > 1 and parts[0] else skill
        if not case_skill:
            raise ValueError(f"{path}: case {name} names no skill in its dir")
        arms = case.get("arms") or {}
        agg = case.get("aggregates") or {}
        runs = arms.get("with") or []
        without = arms.get("without") or []
        count = lambda rs: (len(rs), sum(1 for r in rs if r.get("passed") is True), sum(1 for r in rs if r.get("error")))
        rows.append((
            case_skill, name, *count(runs), num(agg.get("score")),
            *(count(without) + (num(agg.get("scoreWithout")),) if baseline else (None,) * 4),
        ))
        defs = {g.get("name"): g for g in case.get("graders") or [] if isinstance(g, dict)}
        seen, votes = tally_graders(runs)
        seen_w, votes_w = tally_graders(without) if baseline else ({}, {})
        for gname in list(seen) + [n for n in seen_w if n not in seen]:
            d = defs.get(gname) or {}
            config = d.get("config")
            v = seen.get(gname) or [len(seen) + list(seen_w).index(gname), seen_w[gname][1], 0, 0, seen_w[gname][4]]
            w = seen_w.get(gname)
            graders.append((
                case_skill, name, gname, v[0], v[1], v[2], v[3],
                d.get("type"),
                json.dumps(config, sort_keys=True) if isinstance(config, dict) else None,
                grader_description(commit, case.get("dir"), gname),
                votes.get(gname),
                v[4] if baseline else None,
                (w[2] if w else 0) if baseline else None,
                (w[3] if w else 0) if baseline else None,
                votes_w.get(gname),
            ))
    meta = {
        "ablation": ablation,
        "partial": bool(data.get("partial")),
        "cost": data.get("costUsd") if isinstance(data.get("costUsd"), (int, float)) else 0,
        "duration": data.get("durationSeconds") if isinstance(data.get("durationSeconds"), (int, float)) else 0,
        "graders": graders,
    }
    return rows, meta


def write_period(db, *, started_at, model, claude_version, commit, runs_per_case, partial, rows, cost, duration, graders=(), ablation="none"):
    for field, value in (("model", model), ("claude version", claude_version), ("commit", commit), ("date", started_at)):
        if not str(value).strip():
            raise ValueError(f"the period's {field} is empty")
    if runs_per_case < 1:
        raise ValueError("runs per case must be at least 1")
    con = connect(db)
    try:
        with con:
            cur = con.execute(
                "INSERT INTO periods (started_at, model, claude_version, commit_sha, runs_per_case, partial, cost_usd,"
                " duration_seconds, ablation) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (started_at, model, claude_version, commit, runs_per_case, int(partial), cost, duration, ablation),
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


def ingest_files(files, skills_for=None, strict=False, commit=None):
    """Rows and totals from several --json files.

    A file that can't be read stops `ingest` (strict) before anything is
    written; in a period it makes the period partial. So does a file run
    with another ablation than the first: one period has one.
    """
    rows, graders, partial, cost, duration, ablation = [], [], False, 0.0, 0.0, None
    for f in files:
        try:
            r, meta = read_eval_json(f, (skills_for or {}).get(str(f)), commit)
        except (OSError, ValueError) as e:
            if strict:
                die(f"{e}; nothing recorded")
            print(f"bench: {e}", file=sys.stderr)
            partial = True
            continue
        if ablation is None:
            ablation = meta["ablation"]
        elif meta["ablation"] != ablation:
            msg = f"{f}: ablation is {meta['ablation']!r}, the period's {ablation!r}"
            if strict:
                die(f"{msg}; nothing recorded")
            print(f"bench: {msg}", file=sys.stderr)
            partial = True
            continue
        rows += r
        graders += meta["graders"]
        partial = partial or meta["partial"]
        cost += meta["cost"]
        duration += meta["duration"]
    return rows, graders, partial, cost, duration, ablation or "none"


def short_runs(row, runs):
    """Whether a result row has fewer runs than asked for, or an error, in either arm."""
    with_short = row[2] < runs or row[4]
    without_short = row[6] is not None and (row[6] < runs or row[8])
    return bool(with_short or without_short)


def cmd_init(args):
    connect(args.db).close()
    print(f"bench: {args.db} ready")


def cmd_ingest(args):
    rows, graders, partial, cost, duration, ablation = ingest_files(args.json, strict=True, commit=args.commit)
    partial = partial or args.partial or any(short_runs(r, args.runs_per_case) for r in rows)
    try:
        pid = write_period(
            args.db, started_at=args.started_at or now_iso(), model=args.model,
            claude_version=args.claude_version, commit=args.commit, runs_per_case=args.runs_per_case,
            partial=partial, rows=rows, cost=cost, duration=duration, graders=graders, ablation=ablation,
        )
    except (ValueError, sqlite3.Error) as e:
        die(str(e))
    print(f"bench: period {pid}: {len(rows)} cases{' (partial)' if partial else ''} -> {args.db}")


def check_prerequisites():
    missing = [t for t in ("bwrap", "socat") if not shutil.which(t)]
    problems = [f"{t} not found on PATH ({'bubblewrap' if t == 'bwrap' else t} must be installed)" for t in missing]
    if not shutil.which("claude"):
        problems.append("claude not found on PATH")
    if not shutil.which("ast-grep"):
        problems.append(f"ast-grep not found on PATH (setup-annotation-guard's evals need {AST_GREP_VERSION}; "
                        "CLAUDE.md, under Layout, says how to install it)")
    else:
        try:
            r = subprocess.run(["ast-grep", "--version"], capture_output=True, text=True, timeout=30)
            got = r.stdout.strip() if r.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            got = ""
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
    problems = check_prerequisites()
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
    if not ask(f"bench: {len(skills)} skills, {cases} cases x {per} = {billed} billed runs on {args.model}, {args.concurrency} at once. Run them? [y/N]"):
        die("not run; nothing recorded")

    started_at = now_iso()
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True)
    claude_version = version.stdout.rstrip("\n")
    if version.returncode != 0 or not claude_version.strip():
        die("`claude --version` printed nothing; nothing recorded")
    commit = git("rev-parse", "HEAD").strip()
    out = Path(tempfile.mkdtemp(prefix="bench-", dir=os.environ["TMPDIR"]))
    print(f"bench: period {started_at}, commit {commit}, output in {out}")

    files, skills_for, failed = [], {}, False
    for name in skills:
        js = out / f"{name}.json"
        cmd = [
            "claude", "plugin", "eval", "skills", "--eval-dir", f"{name}/tests/evals",
            "--scaffold", "--allow-tools", "Bash", "Write", "Edit", "--trust-plugin",
            "--model", args.model, "--runs", str(RUNS), "--ablation", args.ablation, "--no-publish",
            "--concurrency", str(args.concurrency),
            "--json", str(js), "--report", str(out / f"{name}.html"), "--output-dir", str(out / name),
        ]
        print(f"bench: running {name} ({len(skills[name])} cases)", flush=True)
        try:
            rc = subprocess.run(cmd, cwd=ROOT).returncode
        except KeyboardInterrupt:
            print(f"\nbench: interrupted during {name}; recording what finished as partial", file=sys.stderr)
            failed = True
            if js.is_file():
                files.append(js)
                skills_for[str(js)] = name
            break
        if not js.is_file():
            print(f"bench: {name}: no --json written (exit {rc})", file=sys.stderr)
            failed = True
            continue
        files.append(js)
        skills_for[str(js)] = name

    rows, graders, partial, cost, duration, ablation = ingest_files(files, skills_for, commit=commit)
    if ablation != args.ablation:
        print(f"bench: the evals ran with --ablation {ablation}, not {args.ablation}", file=sys.stderr)
        partial = True
    got = {(r[0], r[1]) for r in rows}
    expected = {(s, c) for s, cs in skills.items() for c in cs}
    missing = sorted(expected - got)
    for s, c in missing:
        print(f"bench: no result for {s}/{c}", file=sys.stderr)
    short = [r for r in rows if short_runs(r, RUNS)]
    for r in short:
        print(f"bench: {r[0]}/{r[1]}: {r[2]} of {RUNS} runs, {r[4]} with an error"
              + (f"; without the skill {r[6]} of {RUNS}, {r[8]} with an error" if r[6] is not None else ""), file=sys.stderr)
    partial = partial or failed or bool(missing) or bool(short)
    try:
        pid = write_period(
            args.db, started_at=started_at, model=args.model, claude_version=claude_version, commit=commit,
            runs_per_case=RUNS, partial=partial, rows=rows, cost=cost, duration=duration, graders=graders,
            ablation=ablation,
        )
    except (ValueError, sqlite3.Error) as e:
        die(str(e))
    print(f"bench: period {pid}: {len(rows)} of {len(expected)} cases{' (partial)' if partial else ''} -> {args.db}")
    print(f"bench: commit {Path(args.db).name} and push to publish it")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="bench.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("period", help="run every skill's evals and record one period")
    sp.add_argument("--model", required=True)
    sp.add_argument("--concurrency", "-j", type=int, default=CONCURRENCY)
    sp.add_argument("--ablation", choices=ABLATIONS, default="none",
                    help="with-without also runs every case without the skill, for a baseline: twice the runs")
    sp.add_argument("--db", default=str(DEFAULT_DB))
    sp.set_defaults(fn=cmd_period)

    si = sub.add_parser("ingest", help="record one period from existing --json files; runs nothing")
    si.add_argument("--db", required=True)
    si.add_argument("--model", required=True)
    si.add_argument("--claude-version", required=True)
    si.add_argument("--commit", required=True)
    si.add_argument("--runs-per-case", type=int, required=True)
    si.add_argument("--started-at")
    si.add_argument("--partial", action="store_true")
    si.add_argument("json", nargs="+")
    si.set_defaults(fn=cmd_ingest)

    sn = sub.add_parser("init", help="create an empty database")
    sn.add_argument("--db", default=str(DEFAULT_DB))
    sn.set_defaults(fn=cmd_init)

    args = p.parse_args(argv)
    return args.fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
