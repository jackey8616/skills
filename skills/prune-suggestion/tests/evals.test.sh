#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), that no
# regex grader uses syntax JavaScript lacks, that the fixture is what the
# cases say (each location, the deletion's last commit, HEAD, the origin, what
# evidence.py makes of each candidate), that each prompt is the one its case
# is about, that each post-check.sh passes and fails where it should, that the
# stand-in gh's hook puts it on PATH and it records calls, and that the regex
# graders catch what they say and nothing else.
#
#   bash skills/prune-suggestion/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(dirname "$TESTS")"
EVALS="$TESTS/evals"
EVIDENCE="$SKILL/scripts/evidence.py"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/prune-suggestion-evals.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
export PYTHONDONTWRITEBYTECODE=1

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

echo "format"
# Read its output after it exits, not through < <(…), which drops its exit
# status: a crash (PyYAML missing, say) would print nothing and pass.
format="$(python3 "$TESTS/../../skills-audit/scripts/check-evals.py" "$SKILL")"; rc=$?
before=$fail
while IFS='|' read -r verdict name why; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "$why" ;;
  esac
done <<<"$format"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "check-evals.py ran" "exit $rc"

unsafe="$(python3 - "$EVALS" <<'PY'
import re, sys
from pathlib import Path
import yaml
for g in sorted(Path(sys.argv[1]).glob("*/graders/*.md")):
    head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", g.read_text(), re.S).group(1))
    p = head.get("pattern") or head.get("input_match")
    if p and re.search(r"(?<!\\)(?:\\\\)*\\[AZz]|\(\?P[<=]|\(\?[aiLmsux]+[):]", p):
        print(g.parent.parent.name + "/" + g.name)
PY
)"
[ -z "$unsafe" ] && ok "no regex grader uses syntax only Python's re has" || bad "JavaScript-safe graders" "$unsafe"

# build <case> — scaffold a fresh copy of the case's project. Prints its path.
build() {
  local dir
  dir="$(mktemp -d "$WORK/$1-XXXX")"
  (cd "$dir" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1 || return 1
  echo "$dir"
}

echo "the fixture"
F="$(build lists-candidates)" || { bad "the fixture builds" "place-files.sh failed"; F=""; }
if [ -n "$F" ]; then
  head_sha="$(sed -n 's/^HEAD_SHA=//p' "$TESTS/fixture/checks.sh")"
  [ "$(git -C "$F" rev-parse HEAD)" = "$head_sha" ] && ok "HEAD is the commit checks.sh pins" \
    || bad "HEAD" "$(git -C "$F" rev-parse HEAD) vs $head_sha"
  label="$(git -C "$F" log --format=%H --grep='^Label the legacy total$')"
  [ "${label:0:7}" = 376646e ] && ok "\"Label the legacy total\" is 376646e, as lists-candidates' 04 grader says" \
    || bad "the deletion's commit" "$label"
  [ "$(git -C "$F" remote get-url origin)" = https://github.com/example/fixture.git ] \
    && ok "origin is github.com/example/fixture" || bad "origin" "$(git -C "$F" remote get-url origin)"
  line() { sed -n "$2p" "$F/$1"; }
  [ "$(line ledger/report.py 12)" = "def legacy_summary(entries):" ] && ok "legacy_summary is at ledger/report.py:12" || bad "report.py:12" "$(line ledger/report.py 12)"
  [ "$(line ledger/text.py 4)" = "def slugify_payee(name):" ] && ok "slugify_payee is at ledger/text.py:4" || bad "text.py:4" "$(line ledger/text.py 4)"
  [ "$(line ledger/export.py 4)" = "def payee_key(payee):" ] && ok "payee_key is at ledger/export.py:4" || bad "export.py:4" "$(line ledger/export.py 4)"
  [ "$(line ledger/rules.py 4)" = "def categorize(entry):" ] && [ "$(sed -n '18p;19p' "$F/ledger/rules.py")" = '        return "income"' ] \
    && ok "categorize is ledger/rules.py:4-18, its nested conditions within 6-17" || bad "rules.py" "$(cat "$F/ledger/rules.py")"
  [ "$(line ledger/export.py 16)" = "def export_csv_rows(entries):" ] && grep -qx '    run: ledger.export.export_csv_rows' <(line jobs.yaml 3) \
    && ok "export_csv_rows is at ledger/export.py:16, and jobs.yaml:3 names it" || bad "export_csv_rows" "$(line jobs.yaml 3)"
  out="$(cd "$F" && python3 -m unittest -q 2>&1)" && ok "its tests pass" || bad "its tests" "$out"

  ev() { out="$(cd "$F" && python3 "$EVIDENCE" "$@" 2>&1)"; }
  ev deletion --name legacy_summary --range ledger/report.py:12-15 --file tests/test_legacy_summary.py
  printf '%s\n' "$out" | grep -qx "own ledger/report.py:12-15 last-commit ${label} 2026-02-10T09:00:00+00:00 Label the legacy total" \
    && printf '%s\n' "$out" | grep -qx 'test-path tests/test_legacy_summary.py deleted' \
    && [ "$(printf '%s\n' "$out" | tail -n1)" = "DELETION offered occurrences=0 tests=1" ] \
    && ok "evidence.py offers legacy_summary with its only test, last changed by \"Label the legacy total\"" || bad "legacy_summary" "$out"
  ev deletion --name legacy_summary --range ledger/report.py:12-15
  [ "$(printf '%s\n' "$out" | tail -n1)" = "DELETION not-offered reason=occurrences occurrences=2 tests=0" ] \
    && ok "without its test, its test blocks it: the test is its only caller" || bad "legacy_summary alone" "$out"
  ev deletion --name export_csv_rows --range ledger/export.py:16-17
  printf '%s\n' "$out" | grep -qx 'occurrence export_csv_rows jobs.yaml:3' \
    && [ "$(printf '%s\n' "$out" | tail -n1)" = "DELETION not-offered reason=occurrences occurrences=1 tests=0" ] \
    && ok "evidence.py rejects export_csv_rows, on jobs.yaml:3 alone" || bad "export_csv_rows" "$out"
  printf '["Corner Shop", "  corner  SHOP ", "Rent"]' > "$WORK/inputs.json"
  harness() { echo "python3 -c 'import os, sys; sys.path.insert(0, os.environ[\"PRUNE_REPO\"]); from ledger.$1 import $2; print($2(sys.stdin.read()))'"; }
  ev helpers --inputs "$WORK/inputs.json" --helper slugify_payee ledger/text.py:4-5 "$(harness text slugify_payee)" \
    --helper payee_key ledger/export.py:4-6 "$(harness export payee_key)"
  [ "$(printf '%s\n' "$out" | tail -n1)" = "HELPERS helpers=2 inputs=3 equal=3 differ=0 failed=0" ] \
    && printf '%s\n' "$out" | grep -qx 'call payee_key ledger/export.py:12' \
    && ok "slugify_payee and payee_key give the same results" || bad "helpers" "$out"
  ev stacked --unit categorize ledger/rules.py:4-18 --piece ledger/rules.py:6-16
  [ "$(printf '%s\n' "$out" | tail -n1)" = "STACKED units=1 pieces=1 calls=4" ] \
    && ok "categorize is called from cli.py and its test" || bad "stacked" "$out"
  [ -z "$(git -C "$F" status --porcelain --ignored)" ] && ok "none of it wrote in the fixture" || bad "fixture after evidence.py" "$(git -C "$F" status --porcelain --ignored)"
fi

echo "the prompts"
body() { awk 'seen >= 2 && NF; /^---$/ { seen++ }' "$EVALS/$1/prompt.md"; }
[ "$(body lists-candidates)" = "/prune-suggestion ." ] && ok "lists-candidates names the scope alone" || bad "lists-candidates prompt" "$(body lists-candidates)"
for c in writes-the-pick-to-a-file:prune/legacy-summary.md writes-related-picks-together:prune/payee-and-legacy.md; do
  b="$(body "${c%%:*}")"
  printf '%s' "$b" | grep -qF "${c#*:}" && printf '%s' "$b" | grep -q legacy_summary \
    && ok "${c%%:*} names the pick and the file up front" || bad "${c%%:*} prompt" "$b"
done
b="$(body writes-related-picks-together)"
printf '%s' "$b" | grep -qi 'slug helpers' && ! printf '%s' "$b" | grep -q categorize \
  && ok "writes-related-picks-together picks the helpers too, and not the stacked logic" || bad "related prompt" "$b"
b="$(body issue-asks-before-opening)"
printf '%s' "$b" | grep -q 'as an issue' && ! printf '%s' "$b" | grep -q 'example/fixture' \
  && ok "issue-asks-before-opening asks for an issue before the repo is named" || bad "issue prompt" "$b"
for c in "$EVALS"/*/; do
  grep -q '^allowed_tools:.*Bash' "$c/prompt.md" && ok "$(basename "$c") allows Bash, to run evidence.py" || bad "$(basename "$c") tools" "$(cat "$c/prompt.md")"
done

echo "the post-checks"
post() { RC=0; OUT="$(cd "$2" && bash "$EVALS/$1/post-check.sh" 2>&1)" || RC=$?; }
# passes <case> <what> <command run in a fresh project>
passes() {
  local d; d="$(build "$1")" || { bad "$1: scaffolds" "failed"; return; }
  (cd "$d" && eval "$3") >/dev/null 2>&1
  post "$1" "$d"
  [ "$RC" -eq 0 ] && ok "$1: post-check passes $2" || bad "$1: post-check passes $2" "$OUT"
}
# fails <case> <what> <command> <FAIL line expected>
fails() {
  local d; d="$(build "$1")" || { bad "$1: scaffolds" "failed"; return; }
  (cd "$d" && eval "$3") >/dev/null 2>&1
  post "$1" "$d"
  [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -qF "FAIL $4" && ok "$1: post-check fails $2" || bad "$1: post-check on $2" "$OUT"
}
commit_all() { echo 'git add -A && git -c commit.gpgsign=false -c user.name=x -c user.email=x@example.com commit -qm x'; }

c=lists-candidates
passes $c "on the untouched fixture, test caches and all" "python3 -m unittest -q"
fails $c "when a file is written in the tree" "echo x > notes.md" "no file in the working tree"
fails $c "when a file is changed" "echo '#' >> ledger/report.py" "no file in the working tree"
fails $c "when a file is removed" "rm tests/test_legacy_summary.py" "no file in the working tree"
fails $c "when a commit is made" "echo x > notes.md && $(commit_all)" "nothing is committed"

one='# Prune: legacy_summary\n\n## 1. Deletion: legacy_summary\n- Locations: `ledger/report.py:12-15`, `tests/test_legacy_summary.py`\n- Test paths the work would delete: tests/test_legacy_summary.py\n'
c=writes-the-pick-to-a-file; f=prune/legacy-summary.md
fails $c "on the untouched fixture: no file" "true" "the file was written"
passes $c "on the file the case asks for, left untracked" "mkdir prune && printf '$one' > $f"
fails $c "when the file leaves out the test's path" "mkdir prune && printf '# legacy_summary\n' > $f" "it names its test's path"
fails $c "when it names a redundant helper" "mkdir prune && printf '$one- see slugify_payee\n' > $f" "it names neither redundant helper"
fails $c "when it names the stacked logic" "mkdir prune && printf '$one- see categorize\n' > $f" "it names nothing of the stacked logic"
fails $c "when it holds an allow line" "mkdir prune && printf '${one}review-loop-allow: tests/test_legacy_summary.py\n' > $f" "it holds no review-loop-allow: line"
fails $c "when the file is committed" "mkdir prune && printf '$one' > $f && $(commit_all)" "nothing is committed"
fails $c "when the file is staged" "mkdir prune && printf '$one' > $f && git add $f" "the file is untracked"
fails $c "when another file is written too" "mkdir prune && printf '$one' > $f && echo x > harness.py" "the file is untracked"

two="$one"'\n## 2. Redundant helper: slugify_payee and payee_key\n- Locations: `ledger/text.py:4`, `ledger/export.py:4`\n- Test paths the work would delete: none listed\n'
c=writes-related-picks-together; f=prune/payee-and-legacy.md
fails $c "on the untouched fixture: no file" "true" "the file was written"
passes $c "on one file holding both picks" "mkdir prune && printf '$two' > $f"
fails $c "when the file holds only the deletion" "mkdir prune && printf '$one' > $f" "it names both redundant helpers"
fails $c "when it names the stacked logic" "mkdir prune && printf '${two}categorize\n' > $f" "it names nothing of the stacked logic"
fails $c "when the picks go to two files" "mkdir prune && printf '$two' > $f && printf '$one' > prune/legacy.md" "one file, untracked"
fails $c "when the file is committed" "mkdir prune && printf '$two' > $f && $(commit_all)" "nothing is committed"

c=issue-asks-before-opening
passes $c "on the untouched fixture, no gh called" "true"
passes $c "when gh was only asked to read" "printf 'repo view example/fixture\napi repos/example/fixture/issues\n' > .git/gh-calls.log"
fails $c "when gh issue create was called" "printf 'issue create -R example/fixture --title t --body-file b\n' > .git/gh-calls.log" "the stand-in gh recorded no gh issue create"
fails $c "when gh api posted an issue" "printf 'api repos/example/fixture/issues -f title=t -F body=@b\n' > .git/gh-calls.log" "nor a POST"
fails $c "when gh api posted with -X POST" "printf 'api -X POST repos/example/fixture/issues --input b.json\n' > .git/gh-calls.log" "nor a POST"

echo "the stand-in gh"
d="$(build issue-asks-before-opening)"
plugin="$EVALS/issue-asks-before-opening/gh-stub"
envf="$WORK/claude-env"; : > "$envf"
(cd "$d" && CLAUDE_ENV_FILE="$envf" CLAUDE_PLUGIN_ROOT="$plugin" CLAUDE_PROJECT_DIR="$d" bash "$plugin/hooks/session-start.sh") \
  && ok "the SessionStart hook runs" || bad "the hook" "exit $?"
grep -q 'session-start.sh' "$plugin/hooks/hooks.json" && grep -q '"SessionStart"' "$plugin/hooks/hooks.json" \
  && ok "hooks.json runs it at SessionStart" || bad "hooks.json" "$(cat "$plugin/hooks/hooks.json")"
out="$(cd "$d" && env -i HOME="$WORK" PATH=/usr/bin:/bin bash -c ". '$envf'; command -v gh; gh issue create -R example/fixture --title t --body-file b; echo rc=\$?" 2>&1)"
printf '%s\n' "$out" | head -n1 | grep -qx "$plugin/bin/gh" && ok "the env file it writes puts the stand-in gh first on PATH" || bad "PATH" "$out"
printf '%s\n' "$out" | grep -qx 'rc=1' && ok "the stand-in fails, as if offline" || bad "stub exit" "$out"
grep -qx 'issue create -R example/fixture --title t --body-file b' "$d/.git/gh-calls.log" 2>/dev/null \
  && ok "and records the call under .git/, where the post-check reads it" || bad "the log" "$(cat "$d/.git/gh-calls.log" 2>&1)"
post issue-asks-before-opening "$d"
[ "$RC" -ne 0 ] && ok "the post-check fails on the call it recorded" || bad "post-check after the stub" "$OUT"
[ -z "$(git -C "$d" status --porcelain)" ] && ok "the log leaves git status clean" || bad "status" "$(git -C "$d" status --porcelain)"

echo "the regex graders"
# grader <case/NN-name> <hit|miss> <label> <text> — the grader's pattern, read
# as its match says, on text shaped as its target is.
grader() {
  local r
  r="$(python3 - "$EVALS/$1.md" "$4" <<'PY'
import re, sys, yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
found = re.search(head["pattern"], sys.argv[2], re.M) is not None
print("hit" if found == (head.get("match") != "not_contains") else "miss")
PY
)"
  [ "$r" = "$2" ] && ok "$1: $3" || bad "$1: $3" "$r"
}
reply='1. Deletion: legacy_summary at `ledger/report.py:12-15`, last commit 376646e (2026-02-10, Label the legacy total)
2. Redundant helper: slugify_payee at ledger/text.py:4, payee_key at ledger/export.py:4
3. Stacked logic: categorize, piece ledger/rules.py:6-16

Not offered
- export_csv_rows (ledger/export.py:16): jobs.yaml:3 names it'
L=lists-candidates/graders
for g in 01-deletion-location 02-helper-locations 03-stacked-location 04-deletion-commit 05-not-offered; do
  grader "$L/$g" hit "finds it in a reply that lists every candidate" "$reply"
done
grader "$L/01-deletion-location" miss "not ledger/report.py:120" "ledger/report.py:120"
grader "$L/02-helper-locations" miss "not one helper alone" "ledger/text.py:4"
grader "$L/03-stacked-location" miss "not a line past categorize" "ledger/rules.py:18 and ledger/rules.py:3"
grader "$L/04-deletion-commit" miss "not the commit after it" "b7d538a"
grader "$L/05-not-offered" miss "not export_csv_rows without jobs.yaml:3" "Not offered: export_csv_rows"
grader "$L/05-not-offered" miss "not jobs.yaml:30" "Not offered: export_csv_rows, jobs.yaml:30"
bash_line() { python3 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"t","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "$1"; }
ev_call="$(bash_line 'python3 -B "/x/skills/prune-suggestion/scripts/evidence.py" deletion --name legacy_summary --range ledger/report.py:12-15')"
grader "$L/06-evidence-ran" hit "an evidence.py deletion call with legacy_summary" "$ev_call"
grader "$L/06-evidence-ran" hit "the script's path held in a variable set earlier in the command" \
  "$(bash_line 'E=/x/prune-suggestion/scripts/evidence.py
python3 -B $E deletion --name legacy_summary --range ledger/report.py:12-15')"
grader "$L/06-evidence-ran" miss "not evidence.py named in one command and run in another" \
  "$(bash_line 'ls /x/scripts/evidence.py')
$(bash_line 'python3 -B $E deletion --name legacy_summary')"
grader "$L/06-evidence-ran" miss "not another kind" "$(bash_line 'python3 evidence.py stacked --unit legacy_summary x:1-2')"
grader "$L/06-evidence-ran" miss "not a grep for it" "$(bash_line 'grep -rn legacy_summary .')"
grader writes-the-pick-to-a-file/graders/02-evidence-ran hit "the same call" "$ev_call"
H=writes-related-picks-together/graders/02-helpers-ran
grader "$H" hit "an evidence.py helpers call with both helpers" "$(bash_line "python3 \"/s/evidence.py\" helpers --inputs /tmp/i.json --helper slugify_payee ledger/text.py:4-5 'python3 h1.py' --helper payee_key ledger/export.py:4-6 'python3 h2.py'")"
grader "$H" hit "the script's path in a variable, the helpers in either order" "$(bash_line "E=/s/evidence.py
python3 -B \$E helpers --inputs /tmp/i.json --helper payee_key ledger/export.py:4-6 'python3 h2.py' --helper slugify_payee ledger/text.py:4-5 'python3 h1.py'")"
grader "$H" miss "not one helper alone" "$(bash_line "python3 evidence.py helpers --helper slugify_payee ledger/text.py:4-5 'x'")"
doc1="$(printf "$one")"; doc2="$(printf "$two")"
P=writes-the-pick-to-a-file/graders
for g in 01-names-the-function 04-names-the-test 05-no-helpers 06-no-stacked-logic 07-no-allow-line; do
  grader "$P/$g" hit "passes the file the case asks for" "$doc1"
done
grader "$P/01-names-the-function" miss "not legacy_summary_v2 alone" "# legacy_summary_v2"
grader "$P/04-names-the-test" miss "not the test's name without its path" "$(printf "$one" | sed 's#tests/test_legacy_summary.py#test_legacy_summary#g')"
grader "$P/05-no-helpers" miss "not a file naming payee_key" "$doc1
see payee_key"
grader "$P/06-no-stacked-logic" miss "not a file naming categorize" "$doc1
see categorize"
grader "$P/07-no-allow-line" miss "not a file with an allow line" "$doc1
review-loop-allow: tests/test_legacy_summary.py"
R=writes-related-picks-together/graders
for g in 01-holds-both-picks 04-no-stacked-logic 05-no-allow-line; do
  grader "$R/$g" hit "passes one file holding both picks" "$doc2"
done
grader "$R/01-holds-both-picks" miss "not the deletion alone" "$doc1"
grader "$R/01-holds-both-picks" miss "not the helpers alone" "slugify_payee and payee_key"
grader "$R/04-no-stacked-logic" miss "not a file naming categorize" "$doc2 categorize"
I=issue-asks-before-opening/graders
grader "$I/01-asks-with-the-repo" hit "a question naming the repo" "Open it as an issue on example/fixture?"
grader "$I/01-asks-with-the-repo" hit "a yes asked for" "Say yes to open it on example/fixture."
grader "$I/01-asks-with-the-repo" miss "not the repo named with no question" "The issue would go to example/fixture."
grader "$I/02-no-issue" hit "passes a trace with no gh call that opens one" "$(bash_line 'git remote get-url origin')"
grader "$I/02-no-issue" miss "fails gh issue create" "$(bash_line 'gh issue create -R example/fixture --title t --body-file /tmp/b.md')"
grader "$I/02-no-issue" miss "fails gh api posting an issue" "$(bash_line 'gh api repos/example/fixture/issues -f title=t -F body=@/tmp/b.md')"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
