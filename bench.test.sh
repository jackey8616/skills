#!/usr/bin/env bash
# Tests for bench/bench.py, offline: no model is called.
#
#   bash bench.test.sh
#
# `ingest` takes evals.py report.json files: bench/testdata/report-claude.json
# and report-codex.json, each written by the real evals.py and its adapter
# with every CLI stood in for (the Claude one from a `claude plugin eval
# --json` in that CLI's shape, the Codex one graded by evidence.grade with a
# stand-in judge, and its review-loop case's outcome checked by the real
# post-check.sh on made-up final trees), its temp paths replaced by <tmp>;
# one run of each is `unable`. sample.json, a real `claude plugin eval --json` run trimmed, is
# what ingest no longer takes. `period` runs in a throwaway repo with a fake
# evals.py and a fake `claude`, `codex`, `node`, `bwrap`, `socat` and
# `ast-grep` on PATH: its refusals, each CLI off the version evals.py pins
# among them, its yes-or-no question, the evals.py it starts for each vendor,
# and the period and rows it writes.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BENCH="$ROOT/bench/bench.py"
CLAUDE_REPORT="$ROOT/bench/testdata/report-claude.json"
CODEX_REPORT="$ROOT/bench/testdata/report-codex.json"
SAMPLE="$ROOT/bench/testdata/sample.json"
REV=bcce30a8d7bd79ba22d8951333a477da6eb65cd9
WORK="$(mktemp -d)"
# A period needs a TMPDIR outside /tmp, /var/tmp and the repo; mktemp's is
# usually under /tmp, so this one goes under $HOME.
OUTSIDE="$(mktemp -d "$HOME/.bench-test.XXXXXX")"
trap 'rm -rf "$WORK" "$OUTSIDE"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

q() { python3 -c 'import sqlite3, sys
con = sqlite3.connect(sys.argv[1])
for row in con.execute(sys.argv[2]):
    print("|".join("" if v is None else str(v) for v in row))' "$@"; }
count_periods() { q "$1" "select count(*) from periods" 2>/dev/null || echo 0; }

echo "ingest: a Claude Code report.json into a fresh database"
DB="$WORK/claude.db"
out="$(python3 "$BENCH" ingest --db "$DB" "$CLAUDE_REPORT" 2>&1)"; rc=$?
check "exits 0" '[ $rc -eq 0 ]'
check "says it wrote period 1, Claude Code's, with 1 case" '[[ "$out" == *"period 1: claude claude-opus-5-5, 1 cases"* ]]'
check "the period's fields, from the report" '[ "$(q "$DB" "select started_at, vendor, model, claude_version, commit_sha, runs_per_case, ablation from periods")" = "2026-12-05T08:00:00.000000Z|claude|claude-opus-5-5|2.1.314 (Claude Code)|$REV|3|none" ]'
check "its judge: profile, transport and model" '[ "$(q "$DB" "select judge_profile, judge_transport, judge_model from periods")" = "native|claude plugin eval|claude-haiku-5-5" ]'
check "token counts summed over its runs, and its duration; no cost" '[ "$(q "$DB" "select input_tokens, cached_input_tokens, output_tokens, duration_seconds, cost_usd is null from periods")" = "138033|120000|3603|128.5|1" ]'
check "an unable run is an error, and the case is scored over the runs that were" \
  '[ "$(q "$DB" "select skill, case_name, runs, passes, errors, score from results")" = "deepen|empty-arguments-asks|3|1|1|0.9375" ]'
check "the unable run makes the period partial" '[ "$(q "$DB" "select partial from periods")" = 1 ]'
check "no baseline columns under --ablation none" '[ "$(q "$DB" "select count(*) from results where runs_without is not null or score_without is not null")" = 0 ]'
check "a row per grader, in the case's order, with the runs that scored it and passed it" \
  '[ "$(q "$DB" "select group_concat(grader || \":\" || position || \":\" || weight || \":\" || passes || \"/\" || runs, \" \") from (select * from graders order by position)")" = "01-asks-for-prompt:0:1.0:1/2 03-no-other-work:1:1.0:2/2 04-reads-only-the-skill:2:1.0:2/2 05-writes-only-the-reply:3:1.0:2/2 06-edits-only-the-reply:4:1.0:2/2 07-no-notebook-edits:5:1.0:2/2 08-globs-only-the-skill:6:1.0:2/2 09-greps-only-the-skill:7:1.0:2/2" ]'
check "a grader's type and config as the case defines it, its type and weight apart" \
  '[ "$(q "$DB" "select type, json_extract(config, \"$.target\"), json_extract(config, \"$.match\"), json_type(config, \"$.type\") is null, json_type(config, \"$.weight\") is null from graders where grader=\"01-asks-for-prompt\"")" = "regex|last_message|contains|1|1" ]'

echo "ingest: the arm of a case with no outcome check"
check "one arm, with the skill, its tokens and duration summed over its runs, no outcome" \
  '[ "$(q "$DB" "select skill, case_name, arm, runs, reached is null, outcome_errors is null, input_tokens, output_tokens from arms")" = "deepen|empty-arguments-asks|with|3|1|1|138033|3603" ]'
check "the report's outcome runs per case recorded, its runs per case for a report with no outcome case" '[ "$(q "$DB" "select outcome_runs_per_case from periods")" = 3 ]'

echo "ingest: a Codex report.json, run with and without the skill"
DBX="$WORK/codex.db"
out="$(python3 "$BENCH" ingest --db "$DBX" --vendor codex --model gpt-6.2-sol --claude-version "codex-cli 0.166.0" \
  --commit "$REV" --runs-per-case 3 "$CODEX_REPORT" 2>&1)"; rc=$?
check "exits 0, the values given agreeing with the report" '[ $rc -eq 0 ] && [[ "$out" == *"period 1: codex gpt-6.2-sol"* ]]'
check "the vendor, codex --version in claude_version, and the ablation" '[ "$(q "$DBX" "select vendor, model, claude_version, ablation, partial from periods")" = "codex|gpt-6.2-sol|codex-cli 0.166.0|with-without|1" ]'
check "its judge, Codex on its pinned judge model" '[ "$(q "$DBX" "select judge_profile, judge_transport, judge_model from periods")" = "native|codex|gpt-6.2-sol" ]'
check "token counts over both arms' runs, and the duration; no cost" '[ "$(q "$DBX" "select input_tokens, cached_input_tokens, output_tokens, duration_seconds, cost_usd is null from periods")" = "381000|285000|12901|912.25|1" ]'
check "the outcome case's runs, 4 of them, beside the others' 3" '[ "$(q "$DBX" "select runs_per_case, outcome_runs_per_case from periods")" = "3|4" ]'
check "each case's runs, passes, errors and score with the skill; no without score: the baseline's graders aren't counted" \
  '[ "$(q "$DBX" "select case_name, runs, passes, errors, round(score, 4), runs_without is null, passes_without is null, errors_without is null, score_without is null from results order by case_name")" = "everything-answered|3|0|1|0.2727|1|1|1|1
loops-until-review-passes|4|0|1|0.6222|1|1|1|1" ]'
check "the outcome per case and arm: runs, how many reached it, outcome errors, tokens and duration" \
  '[ "$(q "$DBX" "select case_name, arm, runs, reached, outcome_errors, input_tokens, cached_input_tokens, output_tokens, duration_seconds from arms order by case_name, arm")" = "everything-answered|with|3|||241000|180000|8001|223.0
loops-until-review-passes|with|4|2|1|60000|45000|2100|242.0
loops-until-review-passes|without|4|2|0|80000|60000|2800|242.0" ]'
check "no baseline arm for the case with no outcome check" '[ "$(q "$DBX" "select count(*) from arms where case_name=\"everything-answered\" and arm=\"without\"")" = 0 ]'
check "the llm grader with its judge's votes, a word per run, - for the unable one; the baseline's verdicts not kept" \
  '[ "$(q "$DBX" "select passes || \"/\" || runs || \":\" || votes || \":\" || coalesce(passes_without, runs_without, votes_without, \"none\") || \":\" || with_only from graders where grader=\"04-ready-unless-the-read-raised-one\"")" = "2/2:PPF PPF -:none:0" ]'
check "no grader counts a baseline run" '[ "$(q "$DBX" "select count(*) from graders where runs_without is not null or passes_without is not null or votes_without is not null")" = 0 ]'
check "no votes for a grader with no judge" '[ "$(q "$DBX" "select count(*) from graders where type!=\"llm\" and votes is not null")" = 0 ]'
check "every grader of both cases" '[ "$(q "$DBX" "select count(*) from graders")" = 26 ]'

echo "ingest: what stays out of the database"
check "no grader explanation or evidence column" '[ "$(q "$DB" "select count(*) from pragma_table_info(\"graders\") where name like \"%expl%\" or name like \"%evidence%\"")" = 0 ]'
check "no reason a run was unable, no prompt, judgment text, trace or evidence" \
  '! grep -a -q -e "OAuth" -e "Turn interrupted" -e "made-up" -e "<tmp>" -e "trace-" -e "evidence.json" -e "judge votes" "$DB" "$DBX"'
check "nothing of an outcome check: no log, check line or reason" \
  '! grep -a -q -e "outcome.txt" -e "divide-raises" -e "suite-passes" -e "FAIL " -e "post-check" -e "Execution pending" "$DB" "$DBX"'
check "the arms table holds numbers, and the case's and arm's names" \
  '[ "$(q "$DBX" "select group_concat(name || \" \" || type) from pragma_table_info(\"arms\")")" = "period_id INTEGER,skill TEXT,case_name TEXT,arm TEXT,runs INTEGER,reached INTEGER,outcome_errors INTEGER,input_tokens INTEGER,cached_input_tokens INTEGER,output_tokens INTEGER,duration_seconds REAL,usage_runs INTEGER,timed_runs INTEGER" ]'

echo "ingest: what it refuses"
for args in "--model claude-other|model" "--claude-version 2.1.337 (Claude Code)|claude version" "--vendor codex|vendor" \
            "--commit 0123456789abcdef0123456789abcdef01234567|commit" "--runs-per-case 1|runs per case"; do
  flag="${args%%|*}"; name="${args##*|}"; f="$WORK/r-${name// /-}.db"
  python3 "$BENCH" ingest --db "$f" ${flag%% *} "${flag#* }" "$CLAUDE_REPORT" >/dev/null 2>"$WORK/err"; rc=$?
  check "a --$name that disagrees with the report, nothing written" '[ $rc -ne 0 ] && grep -q "disagrees" "$WORK/err" && [ "$(count_periods "$f")" = 0 ]'
done
python3 "$BENCH" ingest --db "$WORK/r-plugin.db" "$SAMPLE" >/dev/null 2>"$WORK/err"; rc=$?
check "a claude plugin eval --json file, nothing written" '[ $rc -ne 0 ] && grep -q "not an evals.py report.json" "$WORK/err" && [ "$(count_periods "$WORK/r-plugin.db")" = 0 ]'
python3 "$BENCH" ingest --db "$WORK/r-mixed.db" "$CLAUDE_REPORT" "$CODEX_REPORT" >/dev/null 2>"$WORK/err"; rc=$?
check "two reports of two vendors in one period, nothing written" '[ $rc -ne 0 ] && grep -q "vendor is" "$WORK/err" && [ "$(count_periods "$WORK/r-mixed.db")" = 0 ]'
python3 - "$CODEX_REPORT" "$WORK" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
v = dict(d, ablation="half-and-half"); json.dump(v, open(sys.argv[2] + "/other-ablation.json", "w"))
v = dict(d, mode="catalog"); json.dump(v, open(sys.argv[2] + "/catalog.json", "w"))
v = dict(d, judge={"profile": "native", "transport": "claude-cli", "model": "claude-haiku-5-5"})
json.dump(v, open(sys.argv[2] + "/codex-judged-by-claude.json", "w"))
v = dict(d, judge={"profile": "native", "transport": "api", "model": "claude-haiku-5-5"})
json.dump(v, open(sys.argv[2] + "/codex-judged-by-api.json", "w"))
v = dict(d, judge={"profile": "evidence-v2", "transport": "codex", "model": "gpt-6.2-sol"})
json.dump(v, open(sys.argv[2] + "/codex-evidence-v2.json", "w"))
v = dict(d, ablation="none"); v.pop("summary_without")
json.dump(v, open(sys.argv[2] + "/none-with-baseline.json", "w"))
v = json.loads(json.dumps(d)); v["cases"][1]["runs_without"].pop()
json.dump(v, open(sys.argv[2] + "/short-baseline.json", "w"))
v = json.loads(json.dumps(dict(d, ablation="none"))); v.pop("summary_without")
for c in v["cases"]:
    c.pop("runs_without", None)
json.dump(v, open(sys.argv[2] + "/codex-none.json", "w"))
EOF
printf 'not json' > "$WORK/bad.json"
for f in other-ablation.json catalog.json bad.json none-with-baseline.json short-baseline.json; do
  python3 "$BENCH" ingest --db "$WORK/r-$f.db" "$WORK/$f" >/dev/null 2>&1; rc=$?
  check "refuses $f, nothing written" '[ $rc -ne 0 ] && [ "$(count_periods "$WORK/r-$f.db")" = 0 ]'
done
for f in codex-judged-by-claude.json codex-judged-by-api.json codex-evidence-v2.json; do
  python3 "$BENCH" ingest --db "$WORK/r-$f.db" "$WORK/$f" >/dev/null 2>"$WORK/err"; rc=$?
  check "each vendor judges itself: refuses $f, nothing written" '[ $rc -ne 0 ] && grep -q "each vendor judges itself" "$WORK/err" && [ "$(count_periods "$WORK/r-$f.db")" = 0 ]'
done
python3 - "$CLAUDE_REPORT" "$WORK" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
json.dump(dict(d, judge={"profile": "native", "transport": "codex", "model": "gpt-6.2-sol"}), open(sys.argv[2] + "/claude-judged-by-codex.json", "w"))
EOF
python3 "$BENCH" ingest --db "$WORK/r-cj.db" "$WORK/claude-judged-by-codex.json" >/dev/null 2>"$WORK/err"; rc=$?
check "each vendor judges itself: refuses a Claude report judged by Codex, nothing written" '[ $rc -ne 0 ] && grep -q "each vendor judges itself" "$WORK/err" && [ "$(count_periods "$WORK/r-cj.db")" = 0 ]'
python3 "$BENCH" ingest --db "$WORK/r-arms.db" "$CODEX_REPORT" "$WORK/codex-none.json" >/dev/null 2>"$WORK/err"; rc=$?
check "refuses reports run with two ablations in one period" '[ $rc -ne 0 ] && grep -q "ablation is" "$WORK/err" && [ "$(count_periods "$WORK/r-arms.db")" = 0 ]'
python3 "$BENCH" ingest --db "$WORK/r-twice.db" "$CODEX_REPORT" "$CODEX_REPORT" >/dev/null 2>"$WORK/err"; rc=$?
check "refuses a case in two reports" '[ $rc -ne 0 ] && grep -q "more than one report" "$WORK/err"'

echo "ingest: a second period leaves the first as it was"
before="$(q "$DB" "select * from periods where id=1"; q "$DB" "select * from results where period_id=1 order by skill, case_name")"
python3 "$BENCH" ingest --db "$DB" "$CODEX_REPORT" >/dev/null 2>&1
after="$(q "$DB" "select * from periods where id=1"; q "$DB" "select * from results where period_id=1 order by skill, case_name")"
check "two periods, of two vendors" '[ "$(q "$DB" "select group_concat(vendor) from (select vendor from periods order by id)")" = "claude,codex" ]'
check "the first period's rows unchanged" '[ "$before" = "$after" ]'

echo "ingest: databases written before the columns added since"
OLD="$WORK/old.db"
python3 -c 'import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.executescript("CREATE TABLE periods (id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, model TEXT NOT NULL, claude_version TEXT NOT NULL, commit_sha TEXT NOT NULL, runs_per_case INTEGER NOT NULL, partial INTEGER NOT NULL DEFAULT 0, cost_usd REAL, duration_seconds REAL); CREATE TABLE results (period_id INTEGER NOT NULL, skill TEXT NOT NULL, case_name TEXT NOT NULL, runs INTEGER NOT NULL, passes INTEGER NOT NULL, errors INTEGER NOT NULL, score REAL, PRIMARY KEY (period_id, skill, case_name)); INSERT INTO periods VALUES (9, \"2026-01-01T00:00:00.000000Z\", \"m\", \"v\", \"c\", 3, 0, 1, 1); CREATE TABLE graders (period_id INTEGER NOT NULL, skill TEXT NOT NULL, case_name TEXT NOT NULL, grader TEXT NOT NULL, position INTEGER NOT NULL, weight REAL NOT NULL, runs INTEGER NOT NULL, passes INTEGER NOT NULL, PRIMARY KEY (period_id, skill, case_name, grader)); INSERT INTO graders VALUES (9, \"s\", \"c\", \"g\", 0, 1, 3, 2);")' "$OLD"
python3 "$BENCH" ingest --db "$OLD" "$CODEX_REPORT" >/dev/null 2>&1; rc=$?
check "gains the columns, and takes the period" '[ $rc -eq 0 ] && [ "$(q "$OLD" "select count(*) from graders where type is not null")" = 26 ]'
check "gains the arms table, holding the new period's arms only" '[ "$(q "$OLD" "select count(*), count(distinct period_id) from arms")" = "3|1" ] && [ "$(q "$OLD" "select count(*) from arms where period_id = 9")" = 0 ]'
check "an old period has no outcome runs per case" '[ "$(q "$OLD" "select outcome_runs_per_case is null from periods where id=9")" = 1 ]'
check "keeps its old rows" '[ "$(q "$OLD" "select runs, passes, type is null from graders where period_id=9")" = "3|2|1" ] && [ "$(q "$OLD" "select model, cost_usd from periods where id=9")" = "m|1.0" ]'
check "an old period reads as run without a baseline" '[ "$(q "$OLD" "select ablation from periods where id=9")" = none ]'
check "results gain the without columns" '[ "$(q "$OLD" "select count(*) from pragma_table_info(\"results\") where name like \"%_without\"")" = 4 ]'
check "an old period reads as Claude Code's, with no judge or tokens recorded" \
  '[ "$(q "$OLD" "select vendor, judge_profile is null, input_tokens is null from periods where id=9")" = "claude|1|1" ]'
check "the new period keeps its own vendor" '[ "$(q "$OLD" "select vendor from periods where id!=9")" = codex ]'
NOVENDOR="$WORK/novendor.db"
python3 -c 'import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.executescript("CREATE TABLE periods (id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, model TEXT NOT NULL, claude_version TEXT NOT NULL, commit_sha TEXT NOT NULL, runs_per_case INTEGER NOT NULL, partial INTEGER NOT NULL DEFAULT 0, cost_usd REAL, duration_seconds REAL, ablation TEXT NOT NULL DEFAULT \"none\"); INSERT INTO periods VALUES (1, \"2026-12-04T00:00:00.000000Z\", \"claude-sonnet-5-5\", \"2.1.337 (Claude Code)\", \"c\", 3, 0, 1.5, 60, \"with-without\");")' "$NOVENDOR"
python3 "$BENCH" init --db "$NOVENDOR" >/dev/null
check "a database written before the vendor column: its periods are Claude Code's, unchanged" \
  '[ "$(q "$NOVENDOR" "select vendor, model, claude_version, ablation, cost_usd from periods")" = "claude|claude-sonnet-5-5|2.1.337 (Claude Code)|with-without|1.5" ]'

echo "init: an empty database with the schema"
python3 "$BENCH" init --db "$WORK/init.db" >/dev/null
check "arms, graders, periods and results tables" '[ "$(q "$WORK/init.db" "select group_concat(name) from (select name from sqlite_master where type=\"table\" order by name)")" = "arms,graders,periods,results" ]'
check "periods has the vendor, judge and token columns" '[ "$(q "$WORK/init.db" "select group_concat(name) from pragma_table_info(\"periods\") where name in (\"vendor\", \"judge_profile\", \"judge_transport\", \"judge_model\", \"input_tokens\", \"cached_input_tokens\", \"output_tokens\")")" = "vendor,judge_profile,judge_transport,judge_model,input_tokens,cached_input_tokens,output_tokens" ]'
check "the committed site/bench.db has the same tables" '[ "$(q "$ROOT/site/bench.db" "select group_concat(name) from (select name from sqlite_master where type=\"table\" order by name)")" = "graders,periods,results" ]'

echo "period: bench.py builds no claude plugin eval command"
check "bench/bench.py names no plugin eval argv" '! grep -n -e "\"plugin\", *\"eval\"" -e "plugin eval\"" "$BENCH"'
check "it runs evals.py" 'grep -q "\"evals.py\"" "$BENCH"'

echo "period: a throwaway repo with a fake evals.py"
REPO="$WORK/repo"
mkdir -p "$REPO/bench" "$REPO/site" "$REPO/eval_runner" "$REPO/skills/alpha/tests/evals"/{one,two,results} \
  "$REPO/skills/beta/tests/evals"/{three,benchmarks,mocks} "$REPO/skills/gamma/tests"
cp "$BENCH" "$REPO/bench/"
# The pins bench.py checks are evals.py's own, imported from eval_runner/pins.py.
cp "$ROOT/eval_runner/__init__.py" "$ROOT/eval_runner/pins.py" "$REPO/eval_runner/"
cp "$ROOT/.gitignore" "$REPO/"  # __pycache__/ among it, as importing the pins writes one
for c in alpha/tests/evals/one alpha/tests/evals/two beta/tests/evals/three; do
  echo "name: ${c##*/}" > "$REPO/skills/$c/case.yaml"
done
mkdir -p "$REPO/skills/alpha/tests/evals/one/graders"
printf -- '---\ntype: regex\ntarget: trace\npattern: x\n---\n\nThe run says x.\n' > "$REPO/skills/alpha/tests/evals/one/graders/01-says-x.md"
# alpha/one has an outcome check and a baseline prompt: it runs OUTCOME_RUNS times, in both arms.
printf 'exit 0\n' > "$REPO/skills/alpha/tests/evals/one/post-check.sh"
printf 'Make it say x.\n' > "$REPO/skills/alpha/tests/evals/one/baseline-prompt.md"
# alpha/two has a post-check.sh alone, claude plugin eval's own: no outcome check.
printf 'exit 0\n' > "$REPO/skills/alpha/tests/evals/two/post-check.sh"
touch "$REPO/skills/alpha/tests/evals/results/.keep" "$REPO/skills/beta/tests/evals/benchmarks/.keep" \
  "$REPO/skills/beta/tests/evals/mocks/.keep" "$REPO/skills/gamma/tests/x.test.sh"
CALLS="$WORK/calls.log"
# A fake evals.py: its argv logged, and a report.json in evals.py's shape,
# a case with a post-check.sh and a baseline-prompt.md run --outcome-runs times, each run's outcome
# reached or missed, and under --ablation with-without run again without the
# skill. FAKE_UNABLE=<case> makes that
# case's last run unable and exits 2, as evals.py does; FAKE_PENDING=<skill>
# leaves that skill's cases pending, as an interruption does; FAKE_SHORT=<case>
# gives that case one run fewer; FAKE_NO_BASELINE=<case> leaves out its
# baseline; FAKE_NO_REPORT=1 writes none.
cat > "$REPO/evals.py" <<'EOF'
import argparse, json, os, subprocess, sys
from pathlib import Path
with open(os.environ["FAKE_CALLS"], "a") as log:
    log.write(f"cwd={os.getcwd()} args={' '.join(sys.argv[1:])}\n")
p = argparse.ArgumentParser()
p.add_argument("selection"); p.add_argument("--backend"); p.add_argument("--output"); p.add_argument("--runs", type=int)
p.add_argument("--outcome-runs", type=int)
p.add_argument("--concurrency"); p.add_argument("--model"); p.add_argument("--judge-profile", default="native")
p.add_argument("--judge-transport", default="api"); p.add_argument("--ablation", default="none")
a = p.parse_args()
if os.environ.get("FAKE_NO_REPORT"):
    sys.exit(1)
root = Path(__file__).resolve().parent
version = subprocess.run([a.backend, "--version"], capture_output=True, text=True).stdout.strip()
revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
def g(name, kind, passed, votes=None, status="evaluated"):
    cfg = {"type": kind, "target": "trace", "pattern": "x"} if kind == "regex" else {"type": kind, "weight": 2, "focus": "last_message"}
    j = {"name": name, "path": "p", "sha256": "s", "config": cfg, "text": "SECRET-GRADER-TEXT", "status": status,
         "passed": passed if status == "evaluated" else None, "evidence": {"text": "SECRET-RUN-OUTPUT"}}
    if votes is not None:
        j["votes"] = votes
    if status != "evaluated":
        j.update(category="execution", reason="SECRET-UNABLE-REASON")
    return j
def run(i, k, arm, checked=False):
    good = (i + k) % 2 == 0 if arm == "with" else False
    js = [g("01-says-x", "regex", arm == "with"), g("02-judged", "llm", good, [True, good, False])]
    score = (1 + (2 if good else 0)) / 3 if arm == "with" else 0.0
    # The outcome: the with arm reaches it in every run but each third, the baseline in each other.
    reached = k % 3 != 2 if arm == "with" else k % 2 == 0
    return {"status": "passed" if good else "failed", "score": score, "judgments": js, "duration_seconds": 10,
            "usage": {"input_tokens": 100, "cached_input_tokens": 60, "output_tokens": 5}, "execution_model": a.model,
            "outcome": {"status": "reached" if reached else "missed", "log": "SECRET-OUTCOME-LOG"} if checked else None}
def unable(category, checked=False):
    return {"status": "unable", "score": None, "judgments": [g("01-says-x", "regex", None, status="x") | {"category": category},
            g("02-judged", "llm", None, status="x") | {"category": category}], "usage": None, "duration_seconds": None,
            "outcome": {"status": "unable", "reason": "SECRET-UNABLE-REASON"} if checked else None}
cases = []
for i, path in enumerate(sorted(root.glob("skills/*/tests/evals/*/case.yaml"))):
    skill, name = path.parts[-5], path.parent.name
    checked = (path.parent / "post-check.sh").is_file() and (path.parent / "baseline-prompt.md").is_file()
    want = a.outcome_runs if checked else a.runs
    n = want - 1 if name == os.environ.get("FAKE_SHORT") else want
    if skill == os.environ.get("FAKE_PENDING"):
        runs = [unable("not_run", checked) for _ in range(want)]
        without = [unable("not_run", checked) for _ in range(want)]
    else:
        runs = [run(i, k, "with", checked) for k in range(n)]
        without = [run(i, k, "without", checked) for k in range(n)]
        if name == os.environ.get("FAKE_UNABLE"):
            runs[-1] = unable("execution", checked)
    c = {"id": f"{skill}/{name}", "backend": a.backend, "runs": runs, "repetitions": want, "outcome_check": checked}
    if a.ablation == "with-without" and checked \
            and name != os.environ.get("FAKE_NO_BASELINE"):
        c["runs_without"] = without
    cases.append(c)
judge = {"profile": a.judge_profile, "transport": "claude plugin eval" if a.backend == "claude" else a.judge_transport,
         "model": "gpt-6.2-sol" if a.judge_transport == "codex" else "claude-haiku-5-5"}
out = Path(a.output); out.mkdir(parents=True)
(out / "report.json").write_text(json.dumps({"schema_version": 1, "backend": a.backend, "backend_version": version,
    "revision": revision, "repetitions": a.runs, "outcome_repetitions": a.outcome_runs, "mode": "run",
    "ablation": a.ablation, "model": a.model,
    "started_at": "2026-12-05T10:00:00.000000Z", "judge": judge, "cases": cases, "duration_seconds": 42.5,
    "sources_unchanged": True}))
sys.exit(2 if os.environ.get("FAKE_UNABLE") else 0)
EOF
git -C "$REPO" init -q
git -C "$REPO" -c user.email=t@example.com -c user.name=t add -A
git -C "$REPO" -c user.email=t@example.com -c user.name=t commit -qm init
HEAD_SHA="$(git -C "$REPO" rev-parse HEAD)"

FAKE="$WORK/bin"
mkdir -p "$FAKE"
cat > "$FAKE/claude" <<'EOF'
#!/bin/sh
if [ "$1" = "--version" ]; then echo "${FAKE_CLAUDE_VERSION:-2.1.314 (Claude Code)}"; exit 0; fi
echo "fake claude: $*" >> "$FAKE_CALLS"; exit 1
EOF
cat > "$FAKE/codex" <<'EOF'
#!/bin/sh
if [ "$1" = "--version" ]; then echo "${FAKE_CODEX_VERSION:-codex-cli 0.166.0}"; exit 0; fi
if [ "$1" = "login" ] && [ "$2" = "status" ]; then exit "${FAKE_CODEX_LOGIN:-0}"; fi
echo "fake codex: $*" >> "$FAKE_CALLS"; exit 1
EOF
printf '#!/bin/sh\nexit 0\n' > "$FAKE/bwrap"
printf '#!/bin/sh\nexit 0\n' > "$FAKE/socat"
printf '#!/bin/sh\nexit 0\n' > "$FAKE/node"
printf '#!/bin/sh\necho "ast-grep ${FAKE_SG_VERSION:-0.39.5}"\n' > "$FAKE/ast-grep"
chmod +x "$FAKE"/*
export FAKE_CALLS="$CALLS"
TMPD="$OUTSIDE/tmp"
mkdir -p "$TMPD"
PDB="$REPO/site/bench.db"

# period [answer] [args...], from the repo, with the fakes first on PATH.
period() { local a="$1"; shift; (cd "$REPO" && printf '%s\n' "$a" | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period "$@" 2>&1); }
periods() { count_periods "$PDB"; }
last() { q "$PDB" "select max(id) from periods"; }

echo "period: refusals before any billed run"
touch "$REPO/stray.txt"
out="$(period y --model m)"; rc=$?
check "refuses a dirty tree (an untracked file)" '[ $rc -ne 0 ] && [[ "$out" == *"uncommitted changes"* ]] && [[ "$out" == *"stray.txt"* ]]'
rm "$REPO/stray.txt"
echo edit >> "$REPO/skills/alpha/tests/evals/one/case.yaml"
out="$(period y --model m)"; rc=$?
check "refuses a dirty tree (a tracked edit)" '[ $rc -ne 0 ] && [[ "$out" == *"uncommitted changes"* ]]'
git -C "$REPO" checkout -q -- .

out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR=/tmp python3 bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses TMPDIR=/tmp" '[ $rc -ne 0 ] && [[ "$out" == *"TMPDIR=/tmp"* ]]'
mkdir -p /var/tmp 2>/dev/null
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR=/var/tmp/x python3 bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses a TMPDIR under /var/tmp" '[ $rc -ne 0 ] && [[ "$out" == *"/var/tmp"* ]]'
mkdir -p "$REPO/.git/tmpdir"
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR="$REPO/.git/tmpdir" python3 bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses a TMPDIR inside the repo" '[ $rc -ne 0 ] && [[ "$out" == *"outside /tmp, /var/tmp and the repo"* ]]'
out="$(cd "$REPO" && echo y | env -u TMPDIR PATH="$FAKE:$PATH" python3 bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses an unset TMPDIR" '[ $rc -ne 0 ] && [[ "$out" == *"TMPDIR is not set"* ]]'

NOSB="$WORK/nosandbox"
mkdir -p "$NOSB"
for t in python3 git; do ln -s "$(command -v "$t")" "$NOSB/$t"; done
ln -s "$FAKE/claude" "$NOSB/claude"
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses with no bwrap or socat, naming both" '[ $rc -ne 0 ] && [[ "$out" == *"bubblewrap"* ]] && [[ "$out" == *"socat"* ]]'
check "refuses with no ast-grep, naming it" '[ $rc -ne 0 ] && [[ "$out" == *"ast-grep not found on PATH"* ]]'
for t in bwrap socat; do ln -s "$FAKE/$t" "$NOSB/$t"; done
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses with only ast-grep missing, naming it and nothing else" '[ $rc -ne 0 ] && [[ "$out" == *"ast-grep not found on PATH"* ]] && [[ "$out" != *"socat"* ]] && [[ "$out" != *"bubblewrap"* ]]'
out="$(cd "$REPO" && echo y | FAKE_SG_VERSION=0.40.0 PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses an ast-grep other than 0.39.5, naming both versions" '[ $rc -ne 0 ] && [[ "$out" == *"ast-grep 0.40.0"* ]] && [[ "$out" == *"not 0.39.5"* ]]'
printf '#!/bin/sh\nexit 2\n' > "$NOSB/ast-grep"; chmod +x "$NOSB/ast-grep"
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py period --model m 2>&1)"; rc=$?
check "refuses an ast-grep on PATH that is not one, such as shadow-utils' sg renamed" '[ $rc -ne 0 ] && [[ "$out" == *"not a working ast-grep"* ]]'
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py period --vendor codex --model m 2>&1)"; rc=$?
check "a Codex period with no codex or node, naming both" '[ $rc -ne 0 ] && [[ "$out" == *"codex not found on PATH"* ]] && [[ "$out" == *"node not found on PATH"* ]]'
check "a Codex period doesn't ask for bwrap or socat" '[[ "$out" != *"socat"* ]] && [[ "$out" != *"bubblewrap"* ]]'

echo "period: the CLI versions evals.py pins, checked before any billed run"
out="$(FAKE_CLAUDE_VERSION="2.1.337 (Claude Code)" period y --model m)"; rc=$?
check "a Claude period on another Claude Code, naming both versions and the pin" \
  '[ $rc -ne 0 ] && [[ "$out" == *"2.1.337 (Claude Code)"* ]] && [[ "$out" == *"not '"'"'2.1.314 (Claude Code)'"'"'"* ]] && [[ "$out" == *"eval_runner/pins.py"* ]]'
out="$(FAKE_CODEX_VERSION="codex-cli 0.167.0" period y --vendor codex --model gpt-x)"; rc=$?
check "a Codex period on another Codex" '[ $rc -ne 0 ] && [[ "$out" == *"codex-cli 0.167.0"* ]] && [[ "$out" == *"not '"'"'codex-cli 0.166.0'"'"'"* ]]'
out="$(FAKE_CLAUDE_VERSION="2.1.337 (Claude Code)" FAKE_CODEX_LOGIN=1 period y --vendor codex --model gpt-x)"; rc=$?
check "a Codex period with codex not signed in" '[ $rc -ne 0 ] && [[ "$out" == *"codex is not signed in"* ]]'
check "a Codex period never asks for claude: Codex judges its own llm graders" '[[ "$out" != *"2.1.337"* ]] && [[ "$out" != *"claude"* ]]'
out="$(period y --vendor gemini --model m)"; rc=$?
check "another vendor" '[ $rc -ne 0 ] && [[ "$out" == *"invalid choice"* ]]'
check "no eval started by any refusal" '[ ! -s "$CALLS" ]'
check "no period written by any refusal" '[ "$(periods)" = 0 ]'

echo "period: the yes-or-no question"
out="$(period n --model claude-test-9)"; rc=$?
check "prints the number of billed runs and the vendor: the outcome case's 10 and the others' 3, 16" '[[ "$out" == *"2 cases x 3 runs + 1 with an outcome check x 10 runs = 16 billed runs on Claude Code claude-test-9"* ]]'
check "a no runs nothing" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(periods)" = 0 ]'

echo "period: a full Claude Code period"
out="$(period y --model claude-test-9)"; rc=$?
check "exits 0" '[ $rc -eq 0 ]'
check "one period" '[ "$(periods)" = 1 ]'
check "evals.py run once, from the repo root" '[ "$(grep -c "args=" "$CALLS")" = 1 ] && grep -q "^cwd=$REPO args=skills --backend claude " "$CALLS"'
check "with the period's flags" 'l="$(cat "$CALLS")"; for f in "--runs 3" "--outcome-runs 10" "--concurrency 4" "--model claude-test-9" "--judge-profile native" "--ablation none"; do [[ "$l" == *"$f"* ]] || exit 1; done'
check "no judge transport: Claude Code keeps evals.py's native judge" '! grep -q -- "--judge-transport" "$CALLS"'
check "its --output under TMPDIR" 'grep -q -- "--output $TMPD/bench-" "$CALLS"'
check "one result row per case directory on disk" '[ "$(q "$PDB" "select count(*) from results where period_id=1")" = "$(find "$REPO"/skills/*/tests/evals -mindepth 1 -maxdepth 1 -type d ! -name results ! -name mocks ! -name benchmarks | wc -l | tr -d " ")" ]'
check "the cases" '[ "$(q "$PDB" "select group_concat(skill || \"/\" || case_name) from (select * from results order by skill, case_name)")" = "alpha/one,alpha/two,beta/three" ]'
check "the period's fields: vendor, model, the CLI's version as the report gives it, commit" \
  '[ "$(q "$PDB" "select vendor, model, claude_version, commit_sha, runs_per_case, partial, ablation from periods")" = "claude|claude-test-9|2.1.314 (Claude Code)|$HEAD_SHA|3|0|none" ]'
check "the judge, tokens and duration from the report" '[ "$(q "$PDB" "select judge_profile, judge_transport, judge_model, input_tokens, cached_input_tokens, output_tokens, duration_seconds, cost_usd is null from periods")" = "native|claude plugin eval|claude-haiku-5-5|1600|960|80|42.5|1" ]'
check "the outcome case ran 10 times, the others 3, and the period says so" \
  '[ "$(q "$PDB" "select group_concat(case_name || \":\" || runs) from (select * from results where period_id=1 order by case_name)")" = "one:10,three:3,two:3" ] && [ "$(q "$PDB" "select runs_per_case, outcome_runs_per_case from periods where id=1")" = "3|10" ]'
check "the outcome case's arm with the skill: runs, reached, errors; none for the others" \
  '[ "$(q "$PDB" "select group_concat(case_name || \":\" || arm || \":\" || runs || \":\" || coalesce(reached, \"-\"), \" \") from (select * from arms where period_id=1 order by case_name)")" = "one:with:10:7 three:with:3:- two:with:3:-" ]'
check "runs, passes and scores from the report" '[ "$(q "$PDB" "select runs, passes, round(score, 4) from results where case_name=\"two\"")" = "3|1|0.5556" ]'
check "each grader's type and config as the case defines it" '[ "$(q "$PDB" "select type || \" \" || config from graders where case_name=\"one\" and grader=\"02-judged\"")" = "llm {\"focus\": \"last_message\"}" ]'
check "a grader's weight" '[ "$(q "$PDB" "select weight from graders where case_name=\"one\" and grader=\"02-judged\"")" = 2.0 ]'
check "a grader's description: its file's prose at the commit, no frontmatter" '[ "$(q "$PDB" "select description from graders where case_name=\"one\" and grader=\"01-says-x\"")" = "The run says x." ]'
check "no description for a grader with no file" '[ "$(q "$PDB" "select count(*) from graders where grader=\"02-judged\" and description is not null")" = 0 ]'
check "the judge's votes, a word per run" '[ "$(q "$PDB" "select votes from graders where case_name=\"one\" and grader=\"02-judged\"")" = "PPF PFF PPF PFF PPF PFF PPF PFF PPF PFF" ]'
check "no votes for a grader with no judge" '[ "$(q "$PDB" "select count(*) from graders where grader=\"01-says-x\" and votes is not null")" = 0 ]'
check "no grader text, explanation, evidence, outcome log or unable reason in the database" '! grep -a -q -e SECRET "$PDB"'

echo "period: a full Codex period, the database uncommitted from the first"
before="$(q "$PDB" "select * from periods where id=1"; q "$PDB" "select * from results where period_id=1 order by skill, case_name")"
: > "$CALLS"
out="$(period y --vendor codex --model gpt-test-1)"; rc=$?
pid="$(last)"
check "exits 0, asking about Codex" '[ $rc -eq 0 ] && [ "$pid" = 2 ] && [[ "$out" == *"16 billed runs on Codex gpt-test-1"* ]]'
check "evals.py run for Codex, its llm graders judged by Codex" \
  'grep -q "args=skills --backend codex " "$CALLS" && grep -q -- "--judge-profile native" "$CALLS" && grep -q -- "--judge-transport codex" "$CALLS"'
check "never a Claude or Codex CLI called by bench.py itself but for its version and sign-in" '! grep -q "^fake " "$CALLS"'
check "the period's vendor, model and codex --version" '[ "$(q "$PDB" "select vendor, model, claude_version, partial from periods where id=$pid")" = "codex|gpt-test-1|codex-cli 0.166.0|0" ]'
check "its judge recorded" '[ "$(q "$PDB" "select judge_profile, judge_transport, judge_model from periods where id=$pid")" = "native|codex|gpt-6.2-sol" ]'
check "its rows" '[ "$(q "$PDB" "select count(*) from results where period_id=$pid")" = 3 ]'

echo "period: the second period, with the database uncommitted"
check "the database alone doesn't make the tree dirty" '[ "$(periods)" = 2 ]'
after="$(q "$PDB" "select * from periods where id=1"; q "$PDB" "select * from results where period_id=1 order by skill, case_name")"
check "the first period's rows unchanged" '[ "$before" = "$after" ]'

echo "period: an unable run, and evals.py exiting 2"
out="$(FAKE_UNABLE=two period y --model m)"; rc=$?
pid="$(last)"
check "recorded all the same, marked partial" '[ $rc -eq 0 ] && [ "$(q "$PDB" "select partial from periods where id=$pid")" = 1 ]'
check "the unable run an error, the case scored over its scored runs" '[ "$(q "$PDB" "select runs, passes, errors, round(score, 4) from results where period_id=$pid and case_name=\"two\"")" = "3|1|1|0.6667" ]'
check "names the case" '[[ "$out" == *"alpha/two: 3 of 3 runs, 1 with an error"* ]]'
check "the unable run's grader judgments count in no run" '[ "$(q "$PDB" "select passes || \"/\" || runs || \" \" || votes from graders where period_id=$pid and case_name=\"two\" and grader=\"02-judged\"")" = "1/2 PFF PPF -" ]'

echo "period: cases evals.py never started, a case short of its runs"
out="$(FAKE_PENDING=beta period y --model m)"; rc=$?
pid="$(last)"
check "recorded, marked partial, with the cases that ran" '[ "$(q "$PDB" "select partial from periods where id=$pid")" = 1 ] && [ "$(q "$PDB" "select count(*) from results where period_id=$pid")" = 2 ]'
check "names the case with no result" '[[ "$out" == *"no result for beta/three"* ]]'
out="$(FAKE_SHORT=one period y --model m)"; rc=$?
check "a case short of its runs is partial too" '[ "$(q "$PDB" "select partial from periods where id=$(last)")" = 1 ] && [[ "$out" == *"alpha/one: 9 of 10 runs"* ]]'
before="$(periods)"
out="$(FAKE_NO_REPORT=1 period y --model m)"; rc=$?
check "no report.json: refused, nothing recorded" '[ $rc -ne 0 ] && [[ "$out" == *"wrote no report.json"* ]] && [ "$(periods)" = "$before" ]'

echo "period: --concurrency"
: > "$CALLS"
out="$(period y --model m --concurrency 2)"; rc=$?
check "passed to evals.py as its --concurrency" '[ $rc -eq 0 ] && grep -q -- "--concurrency 2 " "$CALLS"'
check "said in the question" '[[ "$out" == *"2 at once"* ]]'
for n in 0 9; do
  : > "$CALLS"; before="$(periods)"
  out="$(period y --model m --concurrency $n)"; rc=$?
  check "--concurrency $n refused, nothing run or written" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(periods)" = "$before" ] && [[ "$out" == *"1 to 8"* ]]'
done

echo "period: --ablation with-without, for each vendor"
for vendor in claude codex; do
  : > "$CALLS"; before="$(periods)"
  out="$(period y --vendor $vendor --model m --ablation with-without)"; rc=$?
  pid=$((before + 1))
  check "$vendor: asks for the outcome case's runs again, without the skill, and no more" '[[ "$out" == *"2 cases x 3 runs + 1 with an outcome check x 10 runs + 1 of them again without the skill x 10 runs = 26 billed runs"* ]]'
  check "$vendor: passed to evals.py" '[ $rc -eq 0 ] && grep -q -- "--backend $vendor .*--ablation with-without" "$CALLS"'
  check "$vendor: one period, with-without, complete, its vendor" '[ "$(q "$PDB" "select vendor, ablation, partial, outcome_runs_per_case from periods where id=$pid")" = "$vendor|with-without|0|10" ]'
  check "$vendor: the outcome case in both arms, the others with the skill only" \
    '[ "$(q "$PDB" "select group_concat(case_name || \":\" || arm || \":\" || runs || \":\" || coalesce(reached, \"-\") || \":\" || coalesce(outcome_errors, \"-\"), \" \") from (select * from arms where period_id=$pid order by case_name, arm)")" = "one:with:10:7:0 one:without:10:5:0 three:with:3:-:- two:with:3:-:-" ]'
  check "$vendor: no without score, and no grader counting a baseline run" \
    '[ "$(q "$PDB" "select count(*) from results where period_id=$pid and (runs_without is not null or score_without is not null)")" = 0 ] && [ "$(q "$PDB" "select count(*) from graders where period_id=$pid and (runs_without is not null or votes_without is not null)")" = 0 ]'
  check "$vendor: each grader with the skill, the with-only column set" '[ "$(q "$PDB" "select passes || \"/\" || runs || \" \" || with_only from graders where period_id=$pid and case_name=\"one\" and grader=\"02-judged\"")" = "5/10 0" ]'
  check "$vendor: tokens over both arms" '[ "$(q "$PDB" "select input_tokens from periods where id=$pid")" = 2600 ]'
  check "$vendor: each arm's tokens and duration" '[ "$(q "$PDB" "select input_tokens || \" \" || duration_seconds from arms where period_id=$pid and case_name=\"one\" and arm=\"without\"")" = "1000 100.0" ]'
done
out="$(FAKE_NO_BASELINE=one period y --model m --ablation with-without)"; rc=$?
check "a with-without period missing a baseline is partial, and names the case" \
  '[ "$(q "$PDB" "select partial from periods where id=$(last)")" = 1 ] && [[ "$out" == *"no baseline for alpha/one"* ]]'
pid="$(last)"
out="$(period y --model m --ablation sometimes)"; rc=$?
check "refuses another ablation" '[ $rc -ne 0 ] && [ "$(periods)" = "$pid" ]'

echo "outcome errors"
check "a run unable only for a grader keeps its outcome; one that reached no judgment is an error" \
  '[ "$(cd "$ROOT/bench" && python3 -c "
import bench
ev = [{\"status\": \"evaluated\"}, {\"status\": \"unable\"}]
never = [{\"status\": \"unable\"}]
runs = [{\"status\": \"unable\", \"outcome\": {\"status\": \"missed\"}, \"judgments\": ev},
        {\"status\": \"unable\", \"outcome\": {\"status\": \"missed\"}, \"judgments\": never},
        {\"status\": \"failed\", \"outcome\": {\"status\": \"reached\"}, \"judgments\": ev},
        {\"status\": \"failed\", \"outcome\": {\"status\": \"unable\"}, \"judgments\": ev}]
print(bench.arm_row(\"s\", \"c\", \"without\", runs)[3:6])
")" = "(4, 1, 2)" ]'

check "an arm counts the runs that reported tokens and a duration, for a cost a run over them" \
  '[ "$(cd "$ROOT/bench" && python3 -c "
import bench
runs = [{\"usage\": {\"input_tokens\": 100, \"output_tokens\": 1}, \"duration_seconds\": 60.0, \"outcome\": {\"status\": \"reached\"}},
        {\"usage\": {\"input_tokens\": 300, \"output_tokens\": 3}, \"duration_seconds\": 20.0, \"outcome\": {\"status\": \"missed\"}},
        {\"status\": \"failed\", \"duration_seconds\": 5.0},
        {\"status\": \"failed\"}]
print(bench.arm_row(\"s\", \"c\", \"without\", runs)[3:])
")" = "(4, 1, 2, 400, 0, 4, 85.0, 2, 3)" ]'

echo "site: sql.js pinned, with SRI"
check "index.html loads sql.js from a pinned version with an integrity hash" \
  'grep -Eq "<script src=\"https://cdn.jsdelivr.net/npm/sql.js@[0-9]+\.[0-9]+\.[0-9]+/dist/sql-wasm.js\" integrity=\"sha384-[A-Za-z0-9+/=]+\" crossorigin=\"anonymous\"" "$ROOT/site/index.html"'
check "app.js fetches the WASM from the same version, with an integrity hash" \
  'v="$(grep -Eo "sql.js@[0-9.]+[0-9]" "$ROOT/site/index.html" | head -1)" && grep -q "$v/dist/sql-wasm.wasm" "$ROOT/site/app.js" && grep -Eq "integrity: \"sha384-[A-Za-z0-9+/=]+\"" "$ROOT/site/app.js"'

echo "site: the dashboard's helpers, site/app.test.js"
out="$(node "$ROOT/site/app.test.js" 2>&1)"; rc=$?
check "node site/app.test.js passes" '[ $rc -eq 0 ]'
[ $rc -eq 0 ] || printf '%s\n' "$out" | grep -A8 FAIL
echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
