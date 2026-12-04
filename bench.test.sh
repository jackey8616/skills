#!/usr/bin/env bash
# Tests for bench/bench.py, offline: no model is called.
#
#   bash bench.test.sh
#
# `ingest` takes bench/testdata/sample.json, the --json of one real
# `claude plugin eval` run (one case, one run), trimmed, into a fresh
# database. `period` runs in a throwaway repo with a fake `claude`, `bwrap`,
# `socat` and `ast-grep` on PATH: its refusals, ast-grep missing or another
# version among them, its yes-or-no question, the evals it
# starts, and the period and rows it writes.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BENCH="$ROOT/bench/bench.py"
SAMPLE="$ROOT/bench/testdata/sample.json"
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

echo "ingest: the sample into a fresh database"
DB="$WORK/ingest.db"
out="$(python3 "$BENCH" ingest --db "$DB" --model claude-test-1 --claude-version "2.1.336 (Claude Code)" \
  --commit b78da26910679e1fe950c2d96abef562f5d1e6d7 --runs-per-case 1 \
  --started-at 2026-12-04T00:10:27.123456Z "$SAMPLE" 2>&1)"; rc=$?
check "exits 0" '[ $rc -eq 0 ]'
check "says it wrote period 1 with 1 case" '[[ "$out" == *"period 1: 1 cases"* ]]'
check "one period" '[ "$(q "$DB" "select count(*) from periods")" = 1 ]'
check "the period's fields" '[ "$(q "$DB" "select started_at, model, claude_version, commit_sha, runs_per_case, partial from periods")" = "2026-12-04T00:10:27.123456Z|claude-test-1|2.1.336 (Claude Code)|b78da26910679e1fe950c2d96abef562f5d1e6d7|1|0" ]'
check "no period field empty" '[ "$(q "$DB" "select count(*) from periods where trim(started_at)=\"\" or trim(model)=\"\" or trim(claude_version)=\"\" or trim(commit_sha)=\"\" or runs_per_case is null")" = 0 ]'
check "cost and duration from the --json" '[ "$(q "$DB" "select round(cost_usd, 4), duration_seconds from periods")" = "0.0505|25.0" ]'
check "one result row" '[ "$(q "$DB" "select count(*) from results")" = 1 ]'
check "the row: skill, case, runs, passes, errors, score as --json gives it" \
  '[ "$(q "$DB" "select skill, case_name, runs, passes, errors, round(score, 6) from results")" = "deepen|empty-arguments-asks|1|0|0|0.666667" ]'
check "a row per grader, in the case's order, with the runs it passed in" \
  '[ "$(q "$DB" "select group_concat(grader || \":\" || position || \":\" || weight || \":\" || passes || \"/\" || runs, \" \") from (select * from graders order by position)")" = "01-asks-for-prompt:0:1.0:1/1 02-nothing-else:1:1.0:0/1 03-no-other-work:2:1.0:1/1" ]'
check "a grader's type and its judge's votes" '[ "$(q "$DB" "select group_concat(type || \":\" || votes, \" \") from (select * from graders order by position)")" = "llm:PPP llm:FPF llm:PPP" ]'
echo "ingest: a database written before the columns added since"
OLD="$WORK/old.db"
python3 -c 'import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.executescript("CREATE TABLE periods (id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, model TEXT NOT NULL, claude_version TEXT NOT NULL, commit_sha TEXT NOT NULL, runs_per_case INTEGER NOT NULL, partial INTEGER NOT NULL DEFAULT 0, cost_usd REAL, duration_seconds REAL); CREATE TABLE results (period_id INTEGER NOT NULL, skill TEXT NOT NULL, case_name TEXT NOT NULL, runs INTEGER NOT NULL, passes INTEGER NOT NULL, errors INTEGER NOT NULL, score REAL, PRIMARY KEY (period_id, skill, case_name)); INSERT INTO periods VALUES (9, \"2026-01-01T00:00:00.000000Z\", \"m\", \"v\", \"c\", 3, 0, 1, 1); CREATE TABLE graders (period_id INTEGER NOT NULL, skill TEXT NOT NULL, case_name TEXT NOT NULL, grader TEXT NOT NULL, position INTEGER NOT NULL, weight REAL NOT NULL, runs INTEGER NOT NULL, passes INTEGER NOT NULL, PRIMARY KEY (period_id, skill, case_name, grader)); INSERT INTO graders VALUES (9, \"s\", \"c\", \"g\", 0, 1, 3, 2);")' "$OLD"
python3 "$BENCH" ingest --db "$OLD" --model m --claude-version v --commit c --runs-per-case 1 "$SAMPLE" >/dev/null 2>&1; rc=$?
check "gains the columns, and takes the period" '[ $rc -eq 0 ] && [ "$(q "$OLD" "select count(*) from graders where type is not null")" = 3 ]'
check "keeps its old rows" '[ "$(q "$OLD" "select runs, passes, type is null from graders where period_id=9")" = "3|2|1" ]'
check "an old period reads as run without a baseline" '[ "$(q "$OLD" "select ablation from periods where id=9")" = none ]'
check "results gain the without columns" '[ "$(q "$OLD" "select count(*) from pragma_table_info(\"results\") where name like \"%_without\"")" = 4 ]'
check "no grader explanation in the database" '[ "$(q "$DB" "select count(*) from pragma_table_info(\"graders\") where name like \"%expl%\"")" = 0 ]'
check "no transcript, reply or prompt text in the database" '! grep -a -q -e "judge votes" -e "/deepen" -e "trace.jsonl" "$DB"'

echo "ingest: a second period leaves the first as it was"
before="$(q "$DB" "select * from periods where id=1"; q "$DB" "select * from results where period_id=1 order by skill, case_name")"
python3 "$BENCH" ingest --db "$DB" --model claude-test-2 --claude-version "2.1.400 (Claude Code)" \
  --commit 0123456789abcdef0123456789abcdef01234567 --runs-per-case 3 "$SAMPLE" >/dev/null 2>&1
after="$(q "$DB" "select * from periods where id=1"; q "$DB" "select * from results where period_id=1 order by skill, case_name")"
check "two periods" '[ "$(q "$DB" "select count(*) from periods")" = 2 ]'
check "the first period's rows unchanged" '[ "$before" = "$after" ]'
check "fewer runs than asked for makes the period partial" '[ "$(q "$DB" "select partial from periods where id=2")" = 1 ]'
check "two periods on one day stay distinct" '[ "$(q "$DB" "select count(distinct started_at) from periods")" = 2 ]'
check "the second date is a timestamp to the microsecond" \
  '[[ "$(q "$DB" "select started_at from periods where id=2")" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z$ ]]'

echo "ingest: a period run with and without the skill"
WW="$ROOT/bench/testdata/sample-with-without.json"
DBW="$WORK/ww.db"
python3 "$BENCH" ingest --db "$DBW" --model m --claude-version v --commit c --runs-per-case 1 "$WW" >/dev/null 2>&1; rc=$?
check "exits 0, the period's ablation recorded" '[ $rc -eq 0 ] && [ "$(q "$DBW" "select ablation, partial from periods")" = "with-without|0" ]'
check "both arms' runs, passes, errors and scores" \
  '[ "$(q "$DBW" "select runs, passes, errors, round(score, 4), runs_without, passes_without, errors_without, round(score_without, 4) from results")" = "1|1|0|1.0|1|0|0|0.6667" ]'
check "each grader in both arms, with its judge's votes" \
  '[ "$(q "$DBW" "select group_concat(grader || \":\" || passes || \"/\" || runs || \":\" || votes || \":\" || passes_without || \"/\" || runs_without || \":\" || votes_without || \":\" || with_only, \" \") from (select * from graders order by position)")" = "01-asks-for-prompt:1/1:PPP:1/1:PPP:0 02-nothing-else:1/1:PPP:0/1:FFF:0 03-no-other-work:1/1:FPP:1/1:PPP:0" ]'
check "a period with no baseline leaves the without columns empty" '[ "$(q "$DB" "select count(*) from results where runs_without is not null or score_without is not null")" = 0 ] && [ "$(q "$DB" "select ablation from periods where id=1")" = none ]'
python3 "$BENCH" ingest --db "$WORK/mixed.db" --model m --claude-version v --commit c --runs-per-case 1 "$SAMPLE" "$WW" >/dev/null 2>&1; rc=$?
check "refuses files run with two ablations in one period" '[ $rc -ne 0 ] && [ "$(q "$WORK/mixed.db" "select count(*) from periods" 2>/dev/null || echo 0)" = 0 ]'

echo "ingest: what it refuses"
python3 - "$SAMPLE" "$WORK/other-ablation.json" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1])); d["suite"]["ablation"] = "half-and-half"
json.dump(d, open(sys.argv[2], "w"))
EOF
printf 'not json' > "$WORK/bad.json"
for args in "other-ablation.json|ablation" "bad.json|bad"; do
  f="${args%%|*}"; name="${args##*|}"
  python3 "$BENCH" ingest --db "$WORK/r-$name.db" --model m --claude-version v --commit c --runs-per-case 1 "$WORK/$f" >/dev/null 2>&1; rc=$?
  check "refuses $f" '[ $rc -ne 0 ]'
  check "writes no period for $f" '[ "$(q "$WORK/r-$name.db" "select count(*) from periods" 2>/dev/null || echo 0)" = 0 ]'
done
python3 "$BENCH" ingest --db "$WORK/r-empty.db" --model " " --claude-version v --commit c --runs-per-case 1 "$SAMPLE" >/dev/null 2>&1; rc=$?
check "refuses an empty model" '[ $rc -ne 0 ] && [ "$(q "$WORK/r-empty.db" "select count(*) from periods" 2>/dev/null || echo 0)" = 0 ]'
python3 "$BENCH" ingest --db "$WORK/r-cv.db" --model m --claude-version "" --commit c --runs-per-case 1 "$SAMPLE" >/dev/null 2>&1; rc=$?
check "refuses an empty claude version" '[ $rc -ne 0 ]'

echo "init: an empty database with the schema"
python3 "$BENCH" init --db "$WORK/init.db" >/dev/null
check "periods, results and graders tables" '[ "$(q "$WORK/init.db" "select group_concat(name) from (select name from sqlite_master where type=\"table\" order by name)")" = "graders,periods,results" ]'
check "the committed site/bench.db has the same tables" '[ "$(q "$ROOT/site/bench.db" "select group_concat(name) from (select name from sqlite_master where type=\"table\" order by name)")" = "graders,periods,results" ]'

echo "period: a throwaway repo with a fake claude"
REPO="$WORK/repo"
mkdir -p "$REPO/bench" "$REPO/site" "$REPO/skills/alpha/tests/evals"/{one,two,results} \
  "$REPO/skills/beta/tests/evals"/{three,benchmarks,mocks} "$REPO/skills/gamma/tests"
cp "$BENCH" "$REPO/bench/"
for c in alpha/tests/evals/one alpha/tests/evals/two beta/tests/evals/three; do
  echo "name: ${c##*/}" > "$REPO/skills/$c/case.yaml"
done
mkdir -p "$REPO/skills/alpha/tests/evals/one/graders"
printf -- '---\ntype: regex\ntarget: trace\npattern: x\n---\n\nThe run says x.\n' > "$REPO/skills/alpha/tests/evals/one/graders/01-says-x.md"
touch "$REPO/skills/alpha/tests/evals/results/.keep" "$REPO/skills/beta/tests/evals/benchmarks/.keep" \
  "$REPO/skills/beta/tests/evals/mocks/.keep" "$REPO/skills/gamma/tests/x.test.sh"
git -C "$REPO" init -q
git -C "$REPO" -c user.email=t@example.com -c user.name=t add -A
git -C "$REPO" -c user.email=t@example.com -c user.name=t commit -qm init
HEAD_SHA="$(git -C "$REPO" rev-parse HEAD)"

FAKE="$WORK/bin"
mkdir -p "$FAKE"
CALLS="$WORK/calls.log"
cat > "$FAKE/claude" <<'EOF'
#!/usr/bin/env bash
# A fake claude: --version, and `plugin eval` writing a --json in the CLI's shape.
if [ "$1" = "--version" ]; then echo "9.9.9 (Claude Code)"; exit 0; fi
echo "cwd=$PWD args=$*" >> "$FAKE_CALLS"
shift 2
target="$1"; shift
evaldir="" json="" runs=1 ablation=none
while [ $# -gt 0 ]; do
  case "$1" in
    --eval-dir) evaldir="$2"; shift 2 ;;
    --json) json="$2"; shift 2 ;;
    --runs) runs="$2"; shift 2 ;;
    --ablation) ablation="$2"; shift 2 ;;
    *) shift ;;
  esac
done
skill="${evaldir%%/*}"
[ "$skill" = "${FAKE_FAIL:-}" ] && exit 1
python3 - "$target/$evaldir" "$evaldir" "$runs" "$json" "${FAKE_SHORT:-}" "$ablation" <<'PY'
import json, os, sys
evals, rel, runs, out, short, ablation = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6]
cases = []
for i, name in enumerate(sorted(n for n in os.listdir(evals) if os.path.isdir(os.path.join(evals, n)) and n not in ("results", "mocks", "benchmarks"))):
    n = runs - 1 if name == short else runs
    arm = [{"score": 1.0 if (i + k) % 2 == 0 else 0.5, "passed": (i + k) % 2 == 0, "error": None, "costUsd": 0.01, "durationSeconds": 2,
            "graders": [{"name": "01-says-x", "passed": True, "weight": 1, "scored": True, "explanation": "SECRET-RUN-OUTPUT", "evidence": "SECRET-RUN-OUTPUT"},
                        {"name": "02-judged", "passed": (i + k) % 2 == 0, "weight": 2, "scored": True, "explanation": "judge votes",
                         "judgeVotes": [True, (i + k) % 2 == 0, False]}]} for k in range(n)]
    score = sum(r["score"] for r in arm) / len(arm)
    defs = [{"name": "01-says-x", "type": "regex", "weight": 1, "config": {"target": "trace", "pattern": "x", "match": "contains", "flags": ""}},
            {"name": "02-judged", "type": "llm", "weight": 2, "config": {"criteria": "It is judged.", "focus": "last_message"}}]
    arms, agg = {"with": arm}, {"score": score, "passRate": 0}
    if ablation == "with-without":
        arms["without"] = [{"score": 0.5, "passed": False, "error": None,
                            "graders": [{"name": "01-says-x", "passed": False, "weight": 1, "scored": True},
                                        {"name": "02-judged", "passed": True, "weight": 2, "scored": True, "judgeVotes": [True, True, False]}]}
                           for k in range(runs)]
        agg["scoreWithout"] = 0.5
    cases.append({"name": name, "dir": f"{rel}/{name}", "graders": defs, "arms": arms, "aggregates": agg})
json.dump({"schemaVersion": 1, "costUsd": 0.5, "durationSeconds": 10, "partial": False,
           "suite": {"ablation": ablation}, "cases": cases}, open(out, "w"))
PY
EOF
printf '#!/bin/sh\nexit 0\n' > "$FAKE/bwrap"
printf '#!/bin/sh\nexit 0\n' > "$FAKE/socat"
printf '#!/bin/sh\necho "ast-grep ${FAKE_SG_VERSION:-0.39.5}"\n' > "$FAKE/ast-grep"
chmod +x "$FAKE"/*
export FAKE_CALLS="$CALLS"
TMPD="$OUTSIDE/tmp"
mkdir -p "$TMPD"

run_period() { (cd "$REPO" && printf '%s\n' "$1" | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period --model claude-test-9 2>&1); }
periods() { q "$REPO/site/bench.db" "select count(*) from periods" 2>/dev/null || echo 0; }

echo "period: refusals before any billed run"
touch "$REPO/stray.txt"
out="$(run_period y)"; rc=$?
check "refuses a dirty tree (an untracked file)" '[ $rc -ne 0 ] && [[ "$out" == *"uncommitted changes"* ]] && [[ "$out" == *"stray.txt"* ]]'
rm "$REPO/stray.txt"
echo edit >> "$REPO/skills/alpha/tests/evals/one/case.yaml"
out="$(run_period y)"; rc=$?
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
check "no eval started by any refusal" '[ ! -s "$CALLS" ]'
check "no period written by any refusal" '[ "$(periods)" = 0 ]'

echo "period: the yes-or-no question"
out="$(run_period n)"; rc=$?
check "prints the number of billed runs: 3 cases x 3 runs = 9" '[[ "$out" == *"3 cases x 3 runs = 9 billed runs"* ]]'
check "a no runs nothing" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(periods)" = 0 ]'

echo "period: a full period"
out="$(run_period y)"; rc=$?
check "exits 0" '[ $rc -eq 0 ]'
check "one period" '[ "$(periods)" = 1 ]'
check "one result row per case directory on disk" '[ "$(q "$REPO/site/bench.db" "select count(*) from results where period_id=1")" = "$(find "$REPO"/skills/*/tests/evals -mindepth 1 -maxdepth 1 -type d ! -name results ! -name mocks ! -name benchmarks | wc -l | tr -d " ")" ]'
check "the cases" '[ "$(q "$REPO/site/bench.db" "select group_concat(skill || \"/\" || case_name) from (select * from results order by skill, case_name)")" = "alpha/one,alpha/two,beta/three" ]'
check "the period's fields" '[ "$(q "$REPO/site/bench.db" "select model, claude_version, commit_sha, runs_per_case, partial from periods")" = "claude-test-9|9.9.9 (Claude Code)|$HEAD_SHA|3|0" ]'
check "runs, passes and scores from the --json" '[ "$(q "$REPO/site/bench.db" "select runs, passes, round(score, 4) from results where case_name=\"two\"")" = "3|1|0.6667" ]'
check "one eval per skill with evals, gamma left out" '[ "$(wc -l < "$CALLS")" -eq 2 ] && ! grep -q gamma "$CALLS"'
check "each eval run from the repo root against skills/" '! grep -v "^cwd=$REPO args=plugin eval skills --eval-dir " "$CALLS"'
check "with the period's flags" 'while read -r l; do for f in "--model claude-test-9" "--runs 3" "--ablation none" "--scaffold" "--trust-plugin" "--no-publish" "--allow-tools Bash Write Edit" "--concurrency 4"; do [[ "$l" == *"$f"* ]] || exit 1; done; done < "$CALLS"'
check "its --json under TMPDIR" 'grep -q -- "--json $TMPD/bench-" "$CALLS"'
check "each grader's type and config as the case defines it" '[ "$(q "$REPO/site/bench.db" "select type || \" \" || config from graders where case_name=\"one\" and grader=\"02-judged\"")" = "llm {\"criteria\": \"It is judged.\", \"focus\": \"last_message\"}" ]'
check "a grader's description: its file's prose at the commit, no frontmatter" '[ "$(q "$REPO/site/bench.db" "select description from graders where case_name=\"one\" and grader=\"01-says-x\"")" = "The run says x." ]'
check "no description for a grader with no file" '[ "$(q "$REPO/site/bench.db" "select count(*) from graders where grader=\"02-judged\" and description is not null")" = 0 ]'
check "the judge's votes, a word per run" '[ "$(q "$REPO/site/bench.db" "select votes from graders where case_name=\"one\" and grader=\"02-judged\"")" = "PPF PFF PPF" ]'
check "no votes for a grader with no judge" '[ "$(q "$REPO/site/bench.db" "select count(*) from graders where grader=\"01-says-x\" and votes is not null")" = 0 ]'
check "no explanation or evidence in the database" '! grep -a -q SECRET-RUN-OUTPUT "$REPO/site/bench.db"'

echo "period: a second period, with the database uncommitted"
before="$(q "$REPO/site/bench.db" "select * from periods where id=1"; q "$REPO/site/bench.db" "select * from results where period_id=1 order by skill, case_name")"
out="$(run_period y)"; rc=$?
check "runs: the database alone doesn't make the tree dirty" '[ $rc -eq 0 ] && [ "$(periods)" = 2 ]'
after="$(q "$REPO/site/bench.db" "select * from periods where id=1"; q "$REPO/site/bench.db" "select * from results where period_id=1 order by skill, case_name")"
check "the first period's rows unchanged" '[ "$before" = "$after" ]'

echo "period: a run that fails partway"
out="$(FAKE_FAIL=beta run_period y)"; rc=$?
check "recorded, marked partial" '[ "$(periods)" = 3 ] && [ "$(q "$REPO/site/bench.db" "select partial from periods where id=3")" = 1 ]'
check "with the cases that ran" '[ "$(q "$REPO/site/bench.db" "select count(*) from results where period_id=3")" = 2 ]'
check "names the case with no result" '[[ "$out" == *"no result for beta/three"* ]]'
out="$(FAKE_SHORT=one run_period y)"; rc=$?
check "a case short of its runs is partial too" '[ "$(q "$REPO/site/bench.db" "select partial from periods where id=4")" = 1 ] && [[ "$out" == *"alpha/one: 2 of 3 runs"* ]]'

echo "period: --concurrency"
: > "$CALLS"
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period --model m --concurrency 2 2>&1)"; rc=$?
check "passed to each eval as its --concurrency" '[ $rc -eq 0 ] && [ "$(grep -c -- "--concurrency 2 " "$CALLS")" = 2 ]'
check "said in the question" '[[ "$out" == *"2 at once"* ]]'
for n in 0 9; do
  : > "$CALLS"; before="$(periods)"
  out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period --model m --concurrency $n 2>&1)"; rc=$?
  check "--concurrency $n refused, nothing run or written" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(periods)" = "$before" ] && [[ "$out" == *"1 to 8"* ]]'
done

echo "period: --ablation with-without"
: > "$CALLS"; before="$(periods)"
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period --model m --ablation with-without 2>&1)"; rc=$?
check "asks for twice the runs" '[[ "$out" == *"3 cases x 3 runs x 2 arms, with and without the skill = 18 billed runs"* ]]'
check "passed to each eval" '[ $rc -eq 0 ] && [ "$(grep -c -- "--ablation with-without " "$CALLS")" = 2 ]'
pid=$((before + 1))
check "one period, with-without and complete" '[ "$(q "$REPO/site/bench.db" "select ablation, partial from periods where id=$pid")" = "with-without|0" ]'
check "both arms of each case" '[ "$(q "$REPO/site/bench.db" "select count(*) from results where period_id=$pid and runs_without=3 and score_without=0.5")" = 3 ]'
check "both arms of each grader" '[ "$(q "$REPO/site/bench.db" "select passes || \"/\" || runs || \" \" || passes_without || \"/\" || runs_without || \" \" || votes_without from graders where period_id=$pid and case_name=\"one\" and grader=\"02-judged\"")" = "2/3 3/3 PPF PPF PPF" ]'
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py period --model m --ablation sometimes 2>&1)"; rc=$?
check "refuses another ablation" '[ $rc -ne 0 ] && [ "$(periods)" = "$pid" ]'

echo "site: sql.js pinned, with SRI"
check "index.html loads sql.js from a pinned version with an integrity hash" \
  'grep -Eq "<script src=\"https://cdn.jsdelivr.net/npm/sql.js@[0-9]+\.[0-9]+\.[0-9]+/dist/sql-wasm.js\" integrity=\"sha384-[A-Za-z0-9+/=]+\" crossorigin=\"anonymous\"" "$ROOT/site/index.html"'
check "app.js fetches the WASM from the same version, with an integrity hash" \
  'v="$(grep -Eo "sql.js@[0-9.]+[0-9]" "$ROOT/site/index.html" | head -1)" && grep -q "$v/dist/sql-wasm.wasm" "$ROOT/site/app.js" && grep -Eq "integrity: \"sha384-[A-Za-z0-9+/=]+\"" "$ROOT/site/app.js"'

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
