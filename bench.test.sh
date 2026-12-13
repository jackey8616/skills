#!/usr/bin/env bash
# Tests for bench/bench.py, offline: no model is called.
#
#   bash bench.test.sh
#
# bench.py runs in a throwaway repo with a fake complete_rate_evaluator.py and
# follow_rate_evaluator.py, each writing a report.json in its evaluator's
# shape, and a fake `claude`, `codex`, `node`, `bwrap`, `socat` and `ast-grep`
# on PATH: its command line, its refusals before any billed run, its one
# yes-or-no question, the evaluators it starts and in what order, what it
# records as one benchmark run, what it refuses to record, and --only. That
# the real evaluators' reports have the shape bench.py reads is checked in
# evaluator/evals.test.sh, which feeds them to bench.py's reader.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BENCH="$ROOT/bench/bench.py"
WORK="$(mktemp -d)"
WORK="$(cd "$WORK" && pwd -P)"
# bench.py needs a TMPDIR outside /tmp, /var/tmp and the repo; mktemp's is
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
count_runs() { q "$1" "select count(*) from benchmark_runs" 2>/dev/null || echo 0; }

echo "the command line"
out="$(python3 "$BENCH" --help 2>&1)"; rc=$?
check "--help exits 0" '[ $rc -eq 0 ]'
check "--help shows no subcommand" '[[ "$out" != *"{period"* ]] && [[ "$out" != *"ingest"* ]] && [[ "$out" != *"init"* ]] && [[ "$out" != *"period"* ]]'
check "--help shows --model, --vendor, --concurrency, --only follow-rate|complete-rate and --db" \
  'for f in --model --vendor --concurrency "--only {follow-rate,complete-rate}" --db; do [[ "$out" == *"$f"* ]] || exit 1; done'
check "--help shows no --ablation" '[[ "$out" != *"--ablation"* ]]'
check "bench/bench.py names no plugin eval argv" '! grep -n -e "\"plugin\", *\"eval\"" -e "plugin eval\"" "$BENCH"'
check "it runs the two evaluators, and no evals.py" 'grep -q "complete_rate_evaluator.py" "$BENCH" && grep -q "follow_rate_evaluator.py" "$BENCH" && ! grep -q "evals\.py" "$BENCH"'

echo "the committed site/bench.db"
check "its tables: benchmark_runs, complete_results, follow_results and graders" \
  '[ "$(q "$ROOT/site/bench.db" "select group_concat(name) from (select name from sqlite_master where type=\"table\" order by name)")" = "benchmark_runs,complete_results,follow_results,graders" ]'
check "no table or column named for a period" \
  '[ "$(q "$ROOT/site/bench.db" "select count(*) from sqlite_master m join pragma_table_info(m.name) c where m.type=\"table\" and (m.name like \"%period%\" or c.name like \"%period%\")")" = 0 ]'
# The schema came in at 43f0247, 2026-12-07T05:54:31Z: every row since is a
# benchmark run recorded in it, and none older survives.
check "no row recorded before this schema" \
  '[ "$(q "$ROOT/site/bench.db" "select count(*) from benchmark_runs where started_at < \"2026-12-07T05:54:31\"")" = 0 ]'
check "every result and grader row belongs to a benchmark run it holds" \
  '[ "$(q "$ROOT/site/bench.db" "select (select count(*) from complete_results where benchmark_run_id not in (select id from benchmark_runs)) + (select count(*) from follow_results where benchmark_run_id not in (select id from benchmark_runs)) + (select count(*) from graders where benchmark_run_id not in (select id from benchmark_runs))")" = 0 ]'
check "its three runs recorded before the sides intact, 14 complete rate rows each, all without the skill" \
  '[ "$(q "$ROOT/site/bench.db" "select group_concat(id || \":\" || n || \":\" || arms, \" \") from (select b.id, count(c.case_name) n, group_concat(distinct c.arm) arms from benchmark_runs b left join complete_results c on c.benchmark_run_id = b.id where b.id <= 3 group by b.id order by b.id)")" = "1:14:without 2:14:without 3:14:without" ]'
check "each run recorded since, every case with an outcome check on both sides" \
  '[ "$(q "$ROOT/site/bench.db" "select count(*) from (select benchmark_run_id, case_name from complete_results where benchmark_run_id > 3 group by 1, 2 having group_concat(distinct arm) not in (\"with,without\", \"without,with\"))")" = 0 ] && [ "$(q "$ROOT/site/bench.db" "select count(*) from benchmark_runs b where id > 3 and (select count(distinct case_name) from complete_results c where c.benchmark_run_id = b.id) != 14")" = 0 ]'
check "every complete rate row marked a control or not, the controls test-first-code-review's five" \
  '[ "$(q "$ROOT/site/bench.db" "select count(*) from complete_results where control is null or control not in (0, 1)")" = 0 ] && [ "$(q "$ROOT/site/bench.db" "select count(distinct skill || \"/\" || case_name) || \" \" || min(skill) || \" \" || max(skill) from complete_results where control = 1")" = "5 test-first-code-review test-first-code-review" ]'
check "the schema bench.py writes, column for column" \
  '[ "$(q "$ROOT/site/bench.db" "select group_concat(def) from (select m.name || \"|\" || c.name || \"|\" || c.type || \"|\" || c.\"notnull\" || \"|\" || c.pk def from sqlite_master m join pragma_table_info(m.name) c where m.type=\"table\" order by m.name,c.cid)")" = "$(cd "$WORK" && python3 -c "import sys; sys.path.insert(0, \"$ROOT/bench\"); import bench; bench.connect(\"fresh.db\").close()" && q "$WORK/fresh.db" "select group_concat(def) from (select m.name || \"|\" || c.name || \"|\" || c.type || \"|\" || c.\"notnull\" || \"|\" || c.pk def from sqlite_master m join pragma_table_info(m.name) c where m.type=\"table\" order by m.name,c.cid)")" ]'

REPO="$WORK/repo"
mkdir -p "$REPO/bench" "$REPO/site" "$REPO/evaluator/eval_runner" "$REPO/skills/alpha/tests/evals"/{one,two,results} \
  "$REPO/skills/beta/tests/evals"/{three,benchmarks,mocks} "$REPO/skills/gamma/tests"
cp "$BENCH" "$ROOT/bench/migrate.py" "$REPO/bench/"
# The pins bench.py checks are the evaluators' own, imported from evaluator/eval_runner/pins.py.
cp "$ROOT/evaluator/eval_runner/__init__.py" "$ROOT/evaluator/eval_runner/pins.py" "$REPO/evaluator/eval_runner/"
cp "$ROOT/.gitignore" "$REPO/"  # __pycache__/ among it, as importing the pins writes one
for c in alpha/tests/evals/one alpha/tests/evals/two beta/tests/evals/three; do
  echo "name: ${c##*/}" > "$REPO/skills/$c/case.yaml"
done
mkdir -p "$REPO/skills/alpha/tests/evals/one/graders"
printf -- '---\ntype: regex\ntarget: trace\npattern: x\n---\n\nThe run says x.\n' > "$REPO/skills/alpha/tests/evals/one/graders/01-says-x.md"
# alpha/one has an outcome check and a baseline prompt: it has a complete rate.
printf 'exit 0\n' > "$REPO/skills/alpha/tests/evals/one/post-check.sh"
printf 'Make it say x.\n' > "$REPO/skills/alpha/tests/evals/one/baseline-prompt.md"
# alpha/two has a post-check.sh alone, claude plugin eval's own: no outcome check.
printf 'exit 0\n' > "$REPO/skills/alpha/tests/evals/two/post-check.sh"
touch "$REPO/skills/alpha/tests/evals/results/.keep" "$REPO/skills/beta/tests/evals/benchmarks/.keep" \
  "$REPO/skills/beta/tests/evals/mocks/.keep" "$REPO/skills/gamma/tests/x.test.sh"
CALLS="$WORK/calls.log"
# A fake evaluator, the same file under both names, as its name says which:
# its argv logged, and a report.json in its evaluator's shape. The complete
# rate selects the cases with a post-check.sh and a baseline-prompt.md, each
# run on both sides, without the skill and with it, reached or missed, and a
# summary of each side; the follow rate every case, each run graded.
# FAKE_<WHAT>=<rate>[:<name>] makes the named evaluator: FAIL exit 3 with no
# report; NOREPORT exit 0 with none; INTERRUPT write its report marked
# interrupted and exit 130; UNABLE make that case's last run unable and exit
# 2; SHORT give that case one run fewer; for the complete rate, UNABLE and
# SHORT take <case>@<side>, the side without the skill when none is named;
# PENDING leave that skill's cases never started; SIDEGONE leave that side
# out of every case; NOSIDE leave that side out of the summary too; JUDGE
# name another judge transport; MODEL report another model; RUNS report
# another runs per case.
cat > "$REPO/fake_evaluator.py" <<'EOF'
import argparse, json, os, subprocess, sys
from pathlib import Path
rate = "complete-rate" if Path(sys.argv[0]).name.startswith("complete") else "follow-rate"
with open(os.environ["FAKE_CALLS"], "a") as log:
    log.write(f"{rate} cwd={os.getcwd()} args={' '.join(sys.argv[1:])}\n")
def fake(what):
    v = os.environ.get("FAKE_" + what, "")
    r, _, name = v.partition(":")
    return name or True if r == rate else None
p = argparse.ArgumentParser()
p.add_argument("selection"); p.add_argument("--vendor", default="claude"); p.add_argument("--output")
p.add_argument("--runs", type=int, default=10 if rate == "complete-rate" else 3)
p.add_argument("--concurrency"); p.add_argument("--model")
a = p.parse_args()
if fake("FAIL"):
    sys.exit(3)
if fake("NOREPORT"):
    sys.exit(0)
root = Path(__file__).resolve().parents[1]  # the repo: the evaluators live in evaluator/
version = subprocess.run([a.vendor, "--version"], capture_output=True, text=True).stdout.strip()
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
cost = {"usage": {"input_tokens": 100, "cached_input_tokens": 60, "output_tokens": 5}, "duration_seconds": 10,
        "execution_model": a.model}
def follow(i, k):
    good = (i + k) % 2 == 0
    return {"status": "passed" if good else "failed", "score": (1 + (2 if good else 0)) / 3,
            "judgments": [g("01-says-x", "regex", True), g("02-judged", "llm", good, [True, good, False])], **cost}
def complete(k, side="without"):
    # 7 of 10 reached without the skill, 8 of 10 with it.
    status = "reached" if (k % 3 != 2 if side == "without" else k % 5 != 4) else "missed"
    return {"status": status, "outcome": {"status": status, "log": "SECRET-OUTCOME-LOG"}, **cost}
def target(what, side):
    """Whether FAKE_<what> names a case, and on the complete rate this side: <case>[@<side>]."""
    v = fake(what)
    if not isinstance(v, str):
        return None
    name, _, named = v.partition("@")
    return name if rate == "follow-rate" or (named or "without") == side else None
def unable(category):
    if rate == "complete-rate":
        return {"status": "unable", "category": category, "reason": "SECRET-UNABLE-REASON",
                "outcome": {"status": "unable", "reason": "SECRET-UNABLE-REASON"}, "usage": None, "duration_seconds": None}
    return {"status": "unable", "score": None, "usage": None, "duration_seconds": None,
            "judgments": [g("01-says-x", "regex", None, status="x") | {"category": category},
                          g("02-judged", "llm", None, status="x") | {"category": category}]}
cases = []
for i, path in enumerate(sorted(root.glob("skills/*/tests/evals/*/case.yaml"))):
    skill, name = path.parts[-5], path.parent.name
    checked = (path.parent / "post-check.sh").is_file() and (path.parent / "baseline-prompt.md").is_file()
    if rate == "complete-rate" and not checked:
        continue
    def side_runs(side):
        n = a.runs - 1 if name == target("SHORT", side) else a.runs
        if skill == fake("PENDING"):
            return [unable("not_run") for _ in range(a.runs)]
        runs = [complete(k, side) if rate == "complete-rate" else follow(i, k) for k in range(n)]
        if name == target("UNABLE", side):
            runs[-1] = unable("execution")
        return runs
    case = {"id": f"{skill}/{name}", "vendor": a.vendor, "runs_per_case": a.runs}
    if rate == "complete-rate":
        for side in ("without", "with"):
            if side not in (fake("SIDEGONE"), fake("NOSIDE")):
                case[side] = {"runs": side_runs(side)}
    else:
        case["runs"] = side_runs(None)
    cases.append(case)
report = {"schema_version": 2, "evaluator": rate, "vendor": a.vendor, "vendor_version": version, "revision": revision,
          "runs_per_case": int(fake("RUNS")) if fake("RUNS") else a.runs, "mode": "run",
          "model": fake("MODEL") if fake("MODEL") else a.model,
          "started_at": "2026-12-05T10:00:00.000000Z" if rate == "complete-rate" else "2026-12-05T11:00:00.000000Z",
          "interrupted": bool(fake("INTERRUPT")), "cases": cases, "duration_seconds": 42.5, "sources_unchanged": True}
if rate == "complete-rate":
    report["summary"] = {side: {"cases": len(cases)} for side in ("without", "with") if side != fake("NOSIDE")}
if rate == "follow-rate":
    report["judge"] = {"transport": fake("JUDGE") if fake("JUDGE") else ("claude plugin eval" if a.vendor == "claude" else "codex"),
                       "model": "gpt-6.2-sol" if a.vendor == "codex" else "claude-haiku-5-5"}
# --output is a directory under TMPDIR, as the evaluators take it: never a path.
assert not Path(a.output).is_absolute() and ".." not in Path(a.output).parts, a.output
out = Path(os.environ["TMPDIR"], a.output); out.mkdir(parents=True)
(out / "report.json").write_text(json.dumps(report))
if fake("INTERRUPT"):
    sys.exit(130)
sys.exit(2 if fake("UNABLE") else 0)
EOF
cp "$REPO/fake_evaluator.py" "$REPO/evaluator/complete_rate_evaluator.py"
mv "$REPO/fake_evaluator.py" "$REPO/evaluator/follow_rate_evaluator.py"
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
if [ "$1" = "--version" ]; then echo "${FAKE_CODEX_VERSION:-codex-cli 0.177.1}"; exit 0; fi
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

# bench [answer] [args...], from the repo, with the fakes first on PATH.
bench() { local a="$1"; shift; (cd "$REPO" && printf '%s\n' "$a" | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py "$@" 2>&1); }
runs() { count_runs "$PDB"; }
last() { q "$PDB" "select max(id) from benchmark_runs"; }

echo "the old subcommands, refused, running nothing"
for sub in period ingest init; do
  : > "$CALLS"
  out="$(bench y $sub --model m)"; rc=$?
  check "bench.py $sub exits nonzero, runs no evaluator and writes nothing" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(runs)" = 0 ]'
  out="$(bench y $sub)"; rc=$?
  check "bench.py $sub alone exits nonzero, runs nothing" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(runs)" = 0 ]'
done
out="$(bench y --model m --ablation with-without)"; rc=$?
check "--ablation is refused, running nothing" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ]'

echo "refusals before any billed run"
touch "$REPO/stray.txt"
out="$(bench y --model m)"; rc=$?
check "refuses a dirty tree (an untracked file)" '[ $rc -ne 0 ] && [[ "$out" == *"uncommitted changes"* ]] && [[ "$out" == *"stray.txt"* ]]'
rm "$REPO/stray.txt"
echo edit >> "$REPO/skills/alpha/tests/evals/one/case.yaml"
out="$(bench y --model m)"; rc=$?
check "refuses a dirty tree (a tracked edit)" '[ $rc -ne 0 ] && [[ "$out" == *"uncommitted changes"* ]]'
git -C "$REPO" checkout -q -- .

out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR=/tmp python3 bench/bench.py --model m 2>&1)"; rc=$?
check "refuses TMPDIR=/tmp" '[ $rc -ne 0 ] && [[ "$out" == *"TMPDIR=/tmp"* ]]'
mkdir -p /var/tmp 2>/dev/null
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR=/var/tmp/x python3 bench/bench.py --model m 2>&1)"; rc=$?
check "refuses a TMPDIR under /var/tmp" '[ $rc -ne 0 ] && [[ "$out" == *"/var/tmp"* ]]'
mkdir -p "$REPO/.git/tmpdir"
out="$(cd "$REPO" && echo y | PATH="$FAKE:$PATH" TMPDIR="$REPO/.git/tmpdir" python3 bench/bench.py --model m 2>&1)"; rc=$?
check "refuses a TMPDIR inside the repo" '[ $rc -ne 0 ] && [[ "$out" == *"outside /tmp, /var/tmp and the repo"* ]]'
out="$(cd "$REPO" && echo y | env -u TMPDIR PATH="$FAKE:$PATH" python3 bench/bench.py --model m 2>&1)"; rc=$?
check "refuses an unset TMPDIR" '[ $rc -ne 0 ] && [[ "$out" == *"TMPDIR is not set"* ]]'

NOSB="$WORK/nosandbox"
mkdir -p "$NOSB"
for t in python3 git; do ln -s "$(command -v "$t")" "$NOSB/$t"; done
ln -s "$FAKE/claude" "$NOSB/claude"
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py --model m 2>&1)"; rc=$?
check "refuses with no bwrap or socat, naming both" '[ $rc -ne 0 ] && [[ "$out" == *"bubblewrap"* ]] && [[ "$out" == *"socat"* ]]'
check "refuses with no ast-grep, naming it" '[ $rc -ne 0 ] && [[ "$out" == *"ast-grep not found on PATH"* ]]'
for t in bwrap socat; do ln -s "$FAKE/$t" "$NOSB/$t"; done
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py --model m 2>&1)"; rc=$?
check "refuses with only ast-grep missing, naming it and nothing else" '[ $rc -ne 0 ] && [[ "$out" == *"ast-grep not found on PATH"* ]] && [[ "$out" != *"socat"* ]] && [[ "$out" != *"bubblewrap"* ]]'
out="$(cd "$REPO" && echo y | FAKE_SG_VERSION=0.40.0 PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py --model m 2>&1)"; rc=$?
check "refuses an ast-grep other than 0.39.5, naming both versions" '[ $rc -ne 0 ] && [[ "$out" == *"ast-grep 0.40.0"* ]] && [[ "$out" == *"not 0.39.5"* ]]'
printf '#!/bin/sh\nexit 2\n' > "$NOSB/ast-grep"; chmod +x "$NOSB/ast-grep"
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py --model m 2>&1)"; rc=$?
check "refuses an ast-grep on PATH that is not one, such as shadow-utils' sg renamed" '[ $rc -ne 0 ] && [[ "$out" == *"not a working ast-grep"* ]]'
out="$(cd "$REPO" && echo y | PATH="$NOSB" TMPDIR="$TMPD" "$NOSB/python3" bench/bench.py --vendor codex --model m 2>&1)"; rc=$?
check "a Codex benchmark run with no codex or node, naming both" '[ $rc -ne 0 ] && [[ "$out" == *"codex not found on PATH"* ]] && [[ "$out" == *"node not found on PATH"* ]]'
check "a Codex benchmark run doesn't ask for bwrap or socat" '[[ "$out" != *"socat"* ]] && [[ "$out" != *"bubblewrap"* ]]'

echo "the CLI versions pins.py pins, checked before any billed run"
out="$(FAKE_CLAUDE_VERSION="2.1.337 (Claude Code)" bench y --model m)"; rc=$?
check "Claude Code at another version, naming both versions and the pin" \
  '[ $rc -ne 0 ] && [[ "$out" == *"2.1.337 (Claude Code)"* ]] && [[ "$out" == *"not '"'"'2.1.314 (Claude Code)'"'"'"* ]] && [[ "$out" == *"evaluator/eval_runner/pins.py"* ]]'
out="$(FAKE_CODEX_VERSION="codex-cli 0.166.0" bench y --vendor codex --model gpt-x)"; rc=$?
check "Codex at another version" '[ $rc -ne 0 ] && [[ "$out" == *"codex-cli 0.166.0"* ]] && [[ "$out" == *"not '"'"'codex-cli 0.177.1'"'"'"* ]]'
check "unsupported Codex launches no evaluator or billed CLI work" '[ ! -s "$CALLS" ] && [ "$(runs)" = 0 ]'
out="$(FAKE_CLAUDE_VERSION="2.1.337 (Claude Code)" FAKE_CODEX_LOGIN=1 bench y --vendor codex --model gpt-x)"; rc=$?
check "Codex not signed in" '[ $rc -ne 0 ] && [[ "$out" == *"codex is not signed in"* ]]'
check "a Codex benchmark run never asks for claude: Codex judges its own llm graders" '[[ "$out" != *"2.1.337"* ]] && [[ "$out" != *"claude"* ]]'
out="$(bench y --vendor gemini --model m)"; rc=$?
check "another vendor" '[ $rc -ne 0 ] && [[ "$out" == *"invalid choice"* ]]'
out="$(bench y --only both --model m)"; rc=$?
check "another --only" '[ $rc -ne 0 ] && [[ "$out" == *"invalid choice"* ]]'
check "no evaluator started by any refusal" '[ ! -s "$CALLS" ]'
check "no benchmark run written by any refusal" '[ "$(runs)" = 0 ]'

echo "the Codex judge model's pin, checked only when the follow rate runs"
cp -r "$REPO" "$WORK/nojudge"
sed -i.bak "s/^CODEX_JUDGE_MODEL = .*/CODEX_JUDGE_MODEL = ''/" "$WORK/nojudge/evaluator/eval_runner/pins.py" && rm "$WORK/nojudge/evaluator/eval_runner/pins.py.bak"
git -C "$WORK/nojudge" -c user.email=t@example.com -c user.name=t commit -qam "no judge pin"
out="$(cd "$WORK/nojudge" && echo n | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py --vendor codex --model m 2>&1)"; rc=$?
check "a Codex benchmark run with no judge model pinned is refused" '[ $rc -ne 0 ] && [[ "$out" == *"pins no Codex judge model"* ]]'
out="$(cd "$WORK/nojudge" && echo n | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py --vendor codex --only follow-rate --model m 2>&1)"; rc=$?
check "so is a Codex --only follow-rate" '[[ "$out" == *"pins no Codex judge model"* ]]'
out="$(cd "$WORK/nojudge" && echo n | PATH="$FAKE:$PATH" TMPDIR="$TMPD" python3 bench/bench.py --vendor codex --only complete-rate --model m 2>&1)"; rc=$?
check "a Codex --only complete-rate never checks it, and asks" '[[ "$out" != *"judge model"* ]] && [[ "$out" == *"Run them?"* ]]'
check "none of those ran an evaluator" '[ ! -s "$CALLS" ]'

echo "the yes-or-no question"
out="$(bench n --model claude-test-9)"; rc=$?
check "one question, with the billed runs of both: the complete rate's 1 x 2 sides x 10, 20, the follow rate's 3 x 3, 29" \
  '[[ "$out" == *"complete rate 1 cases with an outcome check x 2 sides x 10 runs + follow rate 3 cases x 3 runs = 29 billed runs on Claude Code claude-test-9"* ]] && [ "$(grep -c "Run them?" <<<"$out")" = 1 ]'
check "a no runs nothing" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(runs)" = 0 ]'

echo "a full Claude Code benchmark run"
out="$(bench y --model claude-test-9)"; rc=$?
check "exits 0" '[ $rc -eq 0 ]'
check "one benchmark run" '[ "$(runs)" = 1 ]'
check "the complete rate first, then the follow rate, each once, from the repo root" \
  '[ "$(cut -d" " -f1 "$CALLS" | tr "\n" " ")" = "complete-rate follow-rate " ] && [ "$(grep -c "cwd=$REPO args=skills --vendor claude " "$CALLS")" = 2 ]'
check "each with --model and --concurrency, and no --runs" \
  'while read -r l; do for f in "--model claude-test-9" "--concurrency 4"; do [[ "$l" == *"$f"* ]] || exit 1; done; [[ "$l" != *"--runs"* ]] || exit 1; done < "$CALLS"'
check "its --output bench-<id>/complete-rate and bench-<id>/follow-rate, under TMPDIR, not a path" \
  'while read -r rate l; do [[ "$l" =~ --output\ (bench-[^/ ]+)/$rate(\ |$) ]] && [ -f "$TMPD/${BASH_REMATCH[1]}/$rate/report.json" ] || exit 1; done < "$CALLS"'
check "both in one bench-<id>" '[ "$(grep -o -e "--output bench-[^/ ]*" "$CALLS" | sort -u | wc -l)" -eq 1 ]'
check "neither with a removed flag" '! grep -q -e --ablation -e --judge -e --outcome-runs -e --backend -e --regrade "$CALLS"'
check "the benchmark run's fields" \
  '[ "$(q "$PDB" "select vendor, model, cli_version, commit_sha, partial, follow_runs_per_case, complete_runs_per_case, started_at from benchmark_runs")" = "claude|claude-test-9|2.1.314 (Claude Code)|$HEAD_SHA|0|3|10|2026-12-05T10:00:00.000000Z" ]'
check "its judge, the follow rate's, and the tokens and duration of both, both complete rate sides' runs among them" \
  '[ "$(q "$PDB" "select judge_transport, judge_model, input_tokens, cached_input_tokens, output_tokens, duration_seconds from benchmark_runs")" = "claude plugin eval|claude-haiku-5-5|2900|1740|145|85.0" ]'
check "a complete rate row per side, for the case with an outcome check only, its runs per side 10" \
  '[ "$(q "$PDB" "select group_concat(skill || \"|\" || case_name || \"|\" || arm || \"|\" || runs || \"|\" || reached || \"|\" || errors || \"|\" || input_tokens || \"|\" || duration_seconds || \"|\" || usage_runs || \"|\" || timed_runs, \" \") from (select * from complete_results order by arm desc)")" = "alpha|one|without|10|7|0|1000|100.0|10|10 alpha|one|with|10|8|0|1000|100.0|10|10" ]'
check "a follow rate row per case directory on disk" '[ "$(q "$PDB" "select count(*) from follow_results")" = "$(find "$REPO"/skills/*/tests/evals -mindepth 1 -maxdepth 1 -type d ! -name results ! -name mocks ! -name benchmarks | wc -l | tr -d " ")" ]'
check "each case's runs, passes, errors and score" \
  '[ "$(q "$PDB" "select group_concat(case_name || \":\" || runs || \":\" || passes || \":\" || errors || \":\" || round(score, 4), \" \") from (select * from follow_results order by case_name)")" = "one:3:2:0:0.7778 three:3:2:0:0.7778 two:3:1:0:0.5556" ]'
check "each grader's type and config as the case defines it" '[ "$(q "$PDB" "select type || \" \" || config from graders where case_name=\"one\" and grader=\"02-judged\"")" = "llm {\"focus\": \"last_message\"}" ]'
check "a grader's weight, runs and passes" '[ "$(q "$PDB" "select weight, runs, passes from graders where case_name=\"one\" and grader=\"02-judged\"")" = "2.0|3|2" ]'
check "a grader's description: its file's prose at the commit, no frontmatter" '[ "$(q "$PDB" "select description from graders where case_name=\"one\" and grader=\"01-says-x\"")" = "The run says x." ]'
check "no description for a grader with no file" '[ "$(q "$PDB" "select count(*) from graders where grader=\"02-judged\" and description is not null")" = 0 ]'
check "the judge's votes, a word per run" '[ "$(q "$PDB" "select votes from graders where case_name=\"one\" and grader=\"02-judged\"")" = "PPF PFF PPF" ]'
check "no votes for a grader with no judge" '[ "$(q "$PDB" "select count(*) from graders where grader=\"01-says-x\" and votes is not null")" = 0 ]'
check "no grader text, explanation, evidence, outcome log or unable reason in the database" '! grep -a -q -e SECRET "$PDB"'
check "never a Claude or Codex CLI called by bench.py itself but for its version" '! grep -q "^fake " "$CALLS"'

check "new runs record the full skills tree hash" \
  '[ "$(q "$PDB" "select skills_hash from benchmark_runs")" = "$(git -C "$REPO" rev-parse HEAD:skills)" ]'
check "a case whose outcome check doesn't say it is a control: control 0 on both sides" \
  '[ "$(q "$PDB" "select group_concat(arm || \":\" || control, \" \") from (select * from complete_results order by arm desc)")" = "without:0 with:0" ]'

echo "a full Codex benchmark run, the database uncommitted from the first"
before="$(q "$PDB" "select * from benchmark_runs where id=1"; q "$PDB" "select * from follow_results where benchmark_run_id=1 order by skill, case_name")"
: > "$CALLS"
out="$(bench y --vendor codex --model gpt-6.3-astra)"; rc=$?
id="$(last)"
check "exits 0, asking about Codex" '[ $rc -eq 0 ] && [ "$id" = 2 ] && [[ "$out" == *"29 billed runs on Codex gpt-6.3-astra"* ]]'
check "both evaluators run for Codex" '[ "$(grep -c "args=skills --vendor codex " "$CALLS")" = 2 ]'
check "Astra reaches both evaluators unchanged" '[ "$(grep -c -- "--model gpt-6.3-astra" "$CALLS")" = 2 ]'
check "its vendor, model, codex --version and judge" '[ "$(q "$PDB" "select vendor, model, cli_version, judge_transport, judge_model, partial from benchmark_runs where id=$id")" = "codex|gpt-6.3-astra|codex-cli 0.177.1|codex|gpt-6.2-sol|0" ]'
after="$(q "$PDB" "select * from benchmark_runs where id=1"; q "$PDB" "select * from follow_results where benchmark_run_id=1 order by skill, case_name")"
check "the first benchmark run's rows unchanged" '[ "$before" = "$after" ]'

echo "an old schema is refused before billed work, without migration"
cp "$PDB" "$WORK/current.db"
python3 - "$PDB" <<'OLD_DB'
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as con:
    con.execute('ALTER TABLE benchmark_runs DROP COLUMN skills_hash')
OLD_DB
cp "$PDB" "$WORK/old.db"
: > "$CALLS"
out="$(bench y --model m)"; rc=$?
check "an old database is refused with a migration command before asking or launching evaluators" \
  '[ $rc -ne 0 ] && [[ "$out" == *"bench/migrate.py --db"* ]] && [[ "$out" != *"Run them?"* ]] && [ ! -s "$CALLS" ] && cmp -s "$PDB" "$WORK/old.db"'
cp "$WORK/current.db" "$PDB"
python3 - "$PDB" <<'OLD_DB'
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as con:
    con.execute('ALTER TABLE complete_results DROP COLUMN control')
OLD_DB
cp "$PDB" "$WORK/old.db"
: > "$CALLS"
out="$(bench y --model m)"; rc=$?
check "so is one with skills_hash but no complete_results.control" \
  '[ $rc -ne 0 ] && [[ "$out" == *"bench/migrate.py --db"* ]] && [[ "$out" != *"Run them?"* ]] && [ ! -s "$CALLS" ] && cmp -s "$PDB" "$WORK/old.db"'
cp "$WORK/current.db" "$PDB"

echo "an evaluator that fails as a whole or is interrupted: nothing recorded"
for rate in complete-rate follow-rate; do
  for what in FAIL NOREPORT INTERRUPT; do
    : > "$CALLS"; before="$(runs)"
    out="$(env FAKE_$what=$rate bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
    check "$rate $what: exits nonzero, nothing recorded" '[ $rc -ne 0 ] && [ "$(runs)" = "$before" ] && [[ "$out" == *"nothing recorded"* ]]'
    if [ $rate = complete-rate ]; then
      check "$rate $what: the follow rate never starts" '[ "$(cut -d" " -f1 "$CALLS" | tr "\n" " ")" = "complete-rate " ]'
    else
      check "$rate $what: both ran, the complete rate first" '[ "$(cut -d" " -f1 "$CALLS" | tr "\n" " ")" = "complete-rate follow-rate " ]'
    fi
  done
done

echo "bench.py itself interrupted: nothing recorded, the second never started"
cat > "$WORK/interrupt.py" <<'EOF'
import os, signal, subprocess, sys, time
repo, path, tmp, calls = sys.argv[1:5]
env = dict(os.environ, PATH=path, TMPDIR=tmp, FAKE_SLOW="1")
p = subprocess.Popen([sys.executable, "bench/bench.py", "--model", "m"], cwd=repo, env=env,
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                     start_new_session=True)
p.stdin.write("y\n"); p.stdin.close()
for _ in range(200):
    if os.path.exists(calls) and "complete-rate" in open(calls).read():
        break
    time.sleep(0.05)
time.sleep(0.3)
os.killpg(p.pid, signal.SIGINT)
out = p.stdout.read(); p.wait()
print(p.returncode); print(out)
EOF
# A slow complete rate, so the Ctrl-C lands while it runs.
python3 - "$REPO/evaluator/complete_rate_evaluator.py" <<'EOF'
import sys
p = sys.argv[1]; t = open(p).read()
t = t.replace('a = p.parse_args()\n', 'a = p.parse_args()\nif os.environ.get("FAKE_SLOW"):\n    import time\n    try:\n        time.sleep(30)\n    except KeyboardInterrupt:\n        sys.exit(130)\n', 1)
open(p, "w").write(t)
EOF
git -C "$REPO" -c user.email=t@example.com -c user.name=t commit -qam "slow"
: > "$CALLS"; before="$(runs)"
out="$(python3 "$WORK/interrupt.py" "$REPO" "$FAKE:$PATH" "$TMPD" "$CALLS")"
check "a Ctrl-C during the complete rate: nonzero, nothing recorded" '[ "$(head -1 <<<"$out")" != 0 ] && [ "$(runs)" = "$before" ] && [[ "$out" == *"nothing recorded"* ]]'
check "and the follow rate never started" '[ "$(cut -d" " -f1 "$CALLS" | tr "\n" " ")" = "complete-rate " ]'
HEAD_SHA="$(git -C "$REPO" rev-parse HEAD)"

echo "a report that doesn't match what was asked: nothing recorded"
# RUNS=complete-rate: the runs per case each side declares, other than the 10 a side asked for.
for what in "MODEL=follow-rate:other-model|model" "RUNS=complete-rate:4|runs_per_case" "RUNS=complete-rate:20|runs_per_case" "JUDGE=follow-rate:claude-cli|each vendor judges itself"; do
  setting="${what%%|*}"; says="${what##*|}"
  before="$(runs)"
  out="$(env FAKE_$setting bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
  check "FAKE_$setting: refused, naming it, nothing recorded" '[ $rc -ne 0 ] && [[ "$out" == *"$says"* ]] && [ "$(runs)" = "$before" ]'
done
out="$(env FAKE_JUDGE=follow-rate:"claude plugin eval" bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --vendor codex --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
check "a Codex follow rate judged by Claude Code's judge: refused" '[ $rc -ne 0 ] && [[ "$out" == *"each vendor judges itself"* ]]'

echo "a run that errored, or a case short of its runs: recorded, marked partial"
for rate in complete-rate follow-rate; do
  out="$(env FAKE_UNABLE=$rate:one bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
  id="$(last)"
  check "$rate with an unable run, its evaluator exiting 2: recorded, partial" '[ $rc -eq 0 ] && [ "$(q "$PDB" "select partial from benchmark_runs where id=$id")" = 1 ] && [[ "$out" == *"$rate: alpha/one"*"1 with an error"* ]]'
done
check "the follow rate's unable run an error, the case scored over its scored runs" \
  '[ "$(q "$PDB" "select runs, passes, errors, round(score, 4) from follow_results where benchmark_run_id=$id and case_name=\"one\"")" = "3|1|1|0.6667" ]'
check "the unable run's grader judgments count in no run" '[ "$(q "$PDB" "select passes || \"/\" || runs || \" \" || votes from graders where benchmark_run_id=$id and case_name=\"one\" and grader=\"02-judged\"")" = "1/2 PPF PFF -" ]'
out="$(env FAKE_UNABLE=complete-rate:one bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"
check "the complete rate's unable run an outcome error, left out of reached, on its side alone" \
  '[ "$(q "$PDB" "select group_concat(arm || \":\" || runs || \"|\" || reached || \"|\" || errors, \" \") from (select * from complete_results where benchmark_run_id=$(last) order by arm desc)")" = "without:10|6|1 with:10|8|0" ]'
out="$(env FAKE_UNABLE=complete-rate:one@with bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
check "an error with the skill alone: recorded, partial, naming the side" \
  '[ $rc -eq 0 ] && [ "$(q "$PDB" "select partial from benchmark_runs where id=$(last)")" = 1 ] && [[ "$out" == *"complete-rate: alpha/one with the skill: 10 of 10 runs, 1 with an error"* ]] && [ "$(q "$PDB" "select runs, reached, errors from complete_results where benchmark_run_id=$(last) and arm=\"with\"")" = "10|8|1" ]'
out="$(env FAKE_SHORT=complete-rate:one bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"
check "a complete rate case short of its runs without the skill: partial" '[ "$(q "$PDB" "select partial from benchmark_runs where id=$(last)")" = 1 ] && [[ "$out" == *"alpha/one without the skill: 9 of 10 runs"* ]]'
out="$(env FAKE_SHORT=complete-rate:one@with bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"
check "a complete rate case short of its runs with the skill: partial, its row 9 runs" \
  '[ "$(q "$PDB" "select partial from benchmark_runs where id=$(last)")" = 1 ] && [[ "$out" == *"alpha/one with the skill: 9 of 10 runs"* ]] && [ "$(q "$PDB" "select runs from complete_results where benchmark_run_id=$(last) and arm=\"with\"")" = 9 ]'
out="$(env FAKE_SIDEGONE=complete-rate:with bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
check "a whole side lost, the summary still holding both: recorded, partial, with no row for it" \
  '[ $rc -eq 0 ] && [ "$(q "$PDB" "select partial from benchmark_runs where id=$(last)")" = 1 ] && [[ "$out" == *"no result for alpha/one with the skill"* ]] && [ "$(q "$PDB" "select group_concat(arm) from complete_results where benchmark_run_id=$(last)")" = "without" ]'
for side in with without; do
  before="$(runs)"
  out="$(env FAKE_NOSIDE=complete-rate:$side bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"; rc=$?
  check "a complete rate report whose summary lacks the side $side the skill: refused, naming it, nothing recorded" \
    '[ $rc -ne 0 ] && [[ "$out" == *"has no side '"'"'$side'"'"'"* ]] && [[ "$out" == *"nothing recorded"* ]] && [ "$(runs)" = "$before" ]'
done
out="$(env FAKE_PENDING=follow-rate:beta bash -c 'cd "$0" && printf "y\n" | PATH="$1" TMPDIR="$2" python3 bench/bench.py --model m 2>&1' "$REPO" "$FAKE:$PATH" "$TMPD")"
check "follow rate cases never started: partial, with the cases that ran" \
  '[ "$(q "$PDB" "select partial from benchmark_runs where id=$(last)")" = 1 ] && [ "$(q "$PDB" "select count(*) from follow_results where benchmark_run_id=$(last)")" = 2 ] && [[ "$out" == *"no result for beta/three"* ]]'

echo "--only: one evaluator, nothing recorded"
for rate in complete-rate follow-rate; do
  : > "$CALLS"; before="$(runs)"
  out="$(bench y --only $rate --model m)"; rc=$?
  check "--only $rate: exits 0, runs only it, writes nothing" \
    '[ $rc -eq 0 ] && [ "$(cut -d" " -f1 "$CALLS" | tr "\n" " ")" = "$rate " ] && [ "$(runs)" = "$before" ] && [[ "$out" == *"nothing recorded"* ]]'
done
check "--only asks about its own runs alone" '[[ "$out" == *"follow rate 3 cases x 3 runs = 9 billed runs"* ]] && [[ "$out" != *"complete rate 1"* ]]'

echo "--concurrency"
: > "$CALLS"
out="$(bench y --model m --concurrency 2)"; rc=$?
check "passed to both evaluators" '[ $rc -eq 0 ] && [ "$(grep -c -- "--concurrency 2 " "$CALLS")" = 2 ]'
check "said in the question" '[[ "$out" == *"2 at once"* ]]'
for n in 0 9; do
  : > "$CALLS"; before="$(runs)"
  out="$(bench y --model m --concurrency $n)"; rc=$?
  check "--concurrency $n refused, nothing run or written" '[ $rc -ne 0 ] && [ ! -s "$CALLS" ] && [ "$(runs)" = "$before" ] && [[ "$out" == *"1 to 8"* ]]'
done

echo "a control: its outcome check's opening comment says so, and each of its rows records it"
before="$(q "$PDB" "select group_concat(control) from complete_results")"
printf '#!/usr/bin/env bash\n# The outcome check of one,\n# a control case: the right review says it meets its requirement.\nexit 0\n' > "$REPO/skills/alpha/tests/evals/one/post-check.sh"
git -C "$REPO" -c user.email=t@example.com -c user.name=t commit -qam "one is a control"
out="$(bench y --model m)"; rc=$?
check "recorded: control 1 on both sides" \
  '[ $rc -eq 0 ] && [ "$(q "$PDB" "select group_concat(arm || \":\" || control, \" \") from (select * from complete_results where benchmark_run_id=$(last) order by arm desc)")" = "without:1 with:1" ]'
check "the earlier runs' rows unchanged" '[ "$(q "$PDB" "select group_concat(control) from complete_results where benchmark_run_id < $(last)")" = "$before" ]'

echo "skills identity and explicit offline migration"
python3 - "$ROOT" "$WORK" <<'IDENTITY_TESTS'
import importlib.util, os, shutil, sqlite3, subprocess, sys
from pathlib import Path
root, work = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / 'bench'))
import bench, migrate
repo = work / 'identity-repo'
repo.mkdir()
real_git = shutil.which('git')
def git(*args):
    return subprocess.check_output([real_git, '-C', str(repo), *args], stderr=subprocess.DEVNULL, text=True).strip()
def commit():
    git('add', '-A')
    git('-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-qm', 'fixture')
    return git('rev-parse', 'HEAD')
git('init', '-q')
git('config', 'core.filemode', 'true')
(repo / 'skills/a/scripts').mkdir(parents=True)
(repo / 'skills/a/tests').mkdir()
(repo / 'skills/a/SKILL.md').write_text('skill\n')
(repo / 'skills/a/scripts/run.sh').write_text('echo hello\n')
(repo / 'skills/a/tests/grader.md').write_text('grade\n')
(repo / 'skills/a/link').symlink_to('SKILL.md')
(repo / 'README.md').write_text('readme\n')
base = commit()
bench.ROOT = repo
first = bench.skills_hash(base)
assert first == git('rev-parse', base + ':skills')
assert bench.skills_hash(base) == first
variants = {}
for name in ('skill', 'grader', 'add', 'delete', 'rename', 'mode', 'symlink', 'outside'):
    git('read-tree', '--reset', '-u', base)
    if name == 'skill': (repo / 'skills/a/SKILL.md').write_text('changed\n')
    if name == 'grader': (repo / 'skills/a/tests/grader.md').write_text('new grading\n')
    if name == 'add': (repo / 'skills/a/tests/new\ncase').write_text('new\n')
    if name == 'delete': (repo / 'skills/a/tests/grader.md').unlink()
    if name == 'rename': (repo / 'skills/a/SKILL.md').rename(repo / 'skills/a/renamed.md')
    if name == 'mode': (repo / 'skills/a/scripts/run.sh').chmod(0o755)
    if name == 'symlink':
        (repo / 'skills/a/link').unlink()
        (repo / 'skills/a/link').symlink_to('tests/grader.md')
    if name == 'outside':
        (repo / 'README.md').write_text('different docs\n')
        (repo / 'site').mkdir(exist_ok=True)
        (repo / 'site/app.js').write_text('new website\n')
        (repo / 'evaluator').mkdir(exist_ok=True)
        (repo / 'evaluator/follow_rate_evaluator.py').write_text('new evaluator\n')
    rev = commit()
    variants[name] = rev
    got = bench.skills_hash(rev)
    assert (got == first) == (name == 'outside'), (name, got, first)
git('read-tree', '--reset', '-u', base)
restored = commit()
assert restored != base and bench.skills_hash(restored) == first
# Git replacement refs must not rewrite the meaning of a recorded commit.
git('replace', base, variants['skill'])
assert bench.skills_hash(base) == first
git('replace', '-d', base)
assert bench.skills_hash('f' * 40) is None
assert bench.skills_hash('--help') is None
print('  ok   whole-tree identity: paths, bytes, evals, mode, symlink, restore, outside files and replacements')
# A genuine partial clone has commits but no trees. Identity lookup must not
# lazily fetch its promised objects, even though its local remote is reachable.
git('config', 'uploadpack.allowFilter', 'true')
partial = work / 'partial-clone'
subprocess.run([real_git, '-c', 'protocol.file.allow=always', 'clone', '--quiet',
                '--filter=tree:0', '--no-checkout', repo.as_uri(), str(partial)], check=True)
bench.ROOT = partial
trace = work / 'lazy-fetch.trace'
os.environ['GIT_TRACE'] = str(trace)
try:
    assert bench.skills_hash(restored) is None
    assert 'fetch' not in trace.read_text(), trace.read_text()
finally:
    os.environ.pop('GIT_TRACE', None)
    bench.ROOT = repo
print('  ok   a real partial clone does not lazily fetch missing trees')


# Keep every original row/column from a real database, but use local fixture revisions.
old = work / 'legacy-custom.db'
src = sqlite3.connect(root / 'site/bench.db')
c = sqlite3.connect(old); src.backup(c); src.close()
c.execute('ALTER TABLE benchmark_runs DROP COLUMN skills_hash')
c.execute('UPDATE benchmark_runs SET commit_sha=?', ('f' * 40,))
c.execute('UPDATE benchmark_runs SET commit_sha=? WHERE id=1', (base,))
c.execute('UPDATE benchmark_runs SET commit_sha=? WHERE id=2', (variants['outside'],))
c.execute('UPDATE benchmark_runs SET commit_sha=? WHERE id=3', (variants['skill'],))
c.commit()
columns = {name: [r[1] for r in c.execute(f'PRAGMA table_info({name})')]
           for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
def rows(conn):
    return {name: conn.execute(f'SELECT {",".join(cols)} FROM {name} ORDER BY rowid').fetchall()
            for name, cols in columns.items()}
before = rows(c); c.close()
run_count = len(before['benchmark_runs'])
missing_count = run_count - 3
original_bytes = old.read_bytes()
for check in (bench.check_database, bench.connect):
    try: check(old)
    except ValueError as e: assert 'bench/migrate.py' in str(e)
    else: raise AssertionError('opening an old database must refuse without migrating')
    assert old.read_bytes() == original_bytes
assert migrate.migrate(old) == (3, missing_count, 0)
c = sqlite3.connect(old)
assert rows(c) == before
hashes = dict(c.execute('SELECT id, skills_hash FROM benchmark_runs'))
assert hashes[1] == hashes[2] == first
assert hashes[3] == bench.skills_hash(variants['skill']) != first
assert all(value is None for key, value in hashes.items() if key not in (1, 2, 3))
c.close()
assert migrate.migrate(old) == (0, missing_count, 0)
assert bench.connect(old).execute('SELECT count(*) FROM benchmark_runs').fetchone()[0] == run_count
print('  ok   explicit backfill preserves all original fields and scores, missing sources, and repeat migration')

# The standalone CLI runs with no evaluator/CLI installed and TMPDIR unset.
(repo / 'bench').mkdir(); (repo / 'evaluator/eval_runner').mkdir(parents=True)
for name in ('bench.py', 'migrate.py'): shutil.copyfile(root / 'bench' / name, repo / 'bench' / name)
for name in ('__init__.py', 'pins.py'): shutil.copyfile(root / 'evaluator/eval_runner' / name, repo / 'evaluator/eval_runner' / name)
(repo / 'site').mkdir(exist_ok=True)
def legacy_at(target):
    con = sqlite3.connect(target)
    con.executescript(bench.SCHEMA.replace(',\n  skills_hash TEXT', ''))
    # Minimal row with a real local skills tree; all result tables stay empty.
    con.execute("INSERT INTO benchmark_runs VALUES (1,'date','claude','model','cli',?,0,'judge','model',3,10,1,1,1,1)", (base,))
    con.commit(); con.close()
def run_cli(*args):
    env = {**os.environ, 'PATH': str(work / 'git-only')}
    env.pop('TMPDIR', None)
    return subprocess.run([sys.executable, str(repo / 'bench' / 'migrate.py'), *args], env=env, capture_output=True, text=True)
(work / 'git-only').mkdir(); (work / 'git-only/git').symlink_to(real_git)
default = repo / 'site/bench.db'; custom = work / 'a custom db.sqlite'
for target in (default, custom): legacy_at(target)
for args in ((), ('--db', str(custom))):
    r = run_cli(*args)
    assert r.returncode == 0 and '1 runs backfilled' in r.stdout, (r.stdout, r.stderr)
for target in (default, custom):
    with sqlite3.connect(target) as con:
        assert con.execute('SELECT skills_hash FROM benchmark_runs').fetchone() == (first,)
assert run_cli('--db', str(work/'does-not-exist')).returncode != 0
assert not (work/'does-not-exist').exists()
print('  ok   standalone migration updates default and custom databases, offline, with no evaluators')

# A control: a line of its post-check.sh's opening comment that begins `# a control case`.
for case, text in {
    'k': '#!/usr/bin/env bash\n# The outcome check of k,\n\n# A control case: the review must say MEETS.\nexec true\n',
    'f': '#!/usr/bin/env bash\n# The outcome check of f,\n# a fault case, not a control case.\nexec true\n# a control case after the code counts for nothing\n',
    's': '#!/bin/sh a control case\nexit 0\n',
    'n': 'exit 0\n',
}.items():
    (repo / 'skills/a/tests/evals' / case).mkdir(parents=True)
    (repo / 'skills/a/tests/evals' / case / 'post-check.sh').write_text(text)
git('add', 'skills')
git('-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '-qm', 'cases')
marked = git('rev-parse', 'HEAD'); tree = bench.skills_hash(marked)
assert [bench.control_case(tree, 'a', c) for c in 'kfsn'] == [1, 0, 0, 0]
assert bench.control_case(tree, 'a', 'missing') is None and bench.control_case(first, 'a', 'k') is None
assert bench.control_case('f' * 40, 'a', 'k') is None and bench.control_case(None, 'a', 'k') is None
assert bench.control_case('--help', 'a', 'k') is None
print('  ok   a control is marked in its outcome check\'s opening comment, read from a local skills tree alone')

# A database from before controls: refused until migrated, then each row backfilled from its run's skills tree.
db = work / 'before-controls.db'
con = sqlite3.connect(db); con.executescript(bench.SCHEMA)
con.execute("INSERT INTO benchmark_runs VALUES (1,'date','claude','model','cli',?,0,'judge','model',3,10,1,1,1,1,?)", (marked, tree))
con.execute("INSERT INTO benchmark_runs VALUES (2,'date','claude','model','cli',?,0,'judge','model',3,10,1,1,1,1,NULL)", ('f' * 40,))
for run_id in (1, 2):
    for case in 'kf':
        for arm in ('without', 'with'):
            con.execute("INSERT INTO complete_results (benchmark_run_id, skill, case_name, arm, runs, reached, errors, usage_runs,"
                        " timed_runs) VALUES (?, 'a', ?, ?, 10, 5, 0, 10, 10)", (run_id, case, arm))
con.execute('ALTER TABLE complete_results DROP COLUMN control'); con.commit()
kept = con.execute('SELECT * FROM complete_results ORDER BY rowid').fetchall(); con.close()
for check in (bench.check_database, bench.connect):
    try: check(db)
    except ValueError as e: assert 'bench/migrate.py' in str(e)
    else: raise AssertionError('a database with no complete_results.control must be refused until migrated')
assert migrate.migrate(db) == (0, 1, 4)
con = sqlite3.connect(db)
assert [r[:-1] for r in con.execute('SELECT * FROM complete_results ORDER BY rowid')] == kept, 'every other column kept'
assert dict(((r, c, a), v) for r, c, a, v in con.execute('SELECT benchmark_run_id, case_name, arm, control FROM complete_results')) == {
    (1, 'k', 'without'): 1, (1, 'k', 'with'): 1, (1, 'f', 'without'): 0, (1, 'f', 'with'): 0,
    (2, 'k', 'without'): None, (2, 'k', 'with'): None, (2, 'f', 'without'): None, (2, 'f', 'with'): None}
con.close()
assert migrate.migrate(db) == (0, 1, 0)
bench.check_database(db)
print('  ok   migration adds complete_results.control and backfills it from local skills trees, NULL without one, and repeats')
IDENTITY_TESTS
rc=$?
check "skills identity and migration tests pass" '[ $rc -eq 0 ]'

echo "site: sql.js pinned, with SRI"
check "index.html loads sql.js from a pinned version with an integrity hash" \
  'grep -Eq "<script src=\"https://cdn.jsdelivr.net/npm/sql.js@[0-9]+\.[0-9]+\.[0-9]+/dist/sql-wasm.js\" integrity=\"sha384-[A-Za-z0-9+/=]+\" crossorigin=\"anonymous\"" "$ROOT/site/index.html"'
check "app.js fetches the WASM from the same version, with an integrity hash" \
  'v="$(grep -Eo "sql.js@[0-9.]+[0-9]" "$ROOT/site/index.html" | head -1)" && grep -q "$v/dist/sql-wasm.wasm" "$ROOT/site/app.js" && grep -Eq "integrity: \"sha384-[A-Za-z0-9+/=]+\"" "$ROOT/site/app.js"'

echo "site: the dashboard, site/app.test.js"
out="$(node "$ROOT/site/app.test.js" 2>&1)"; rc=$?
check "node site/app.test.js passes" '[ $rc -eq 0 ]'
[ $rc -eq 0 ] || printf '%s\n' "$out" | grep -A8 FAIL
echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
