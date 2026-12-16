#!/usr/bin/env bash
# Tests for check-evals.py, the check every skill's tests/evals.test.sh runs
# on its eval cases. Offline: a made-up skill `widget` with three eval cases,
# and a skill `helper` beside it, each check broken in a copy in turn.
#
#   bash check-evals.test.sh
set -uo pipefail

CHECK="$(cd "$(dirname "$0")" && pwd)/check-evals.py"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }
check() { if eval "$2"; then ok "$1"; else bad "$1" "$3"; fi; }

# A user-invoked skill `widget` with a case that builds a git repo, one that
# invokes it with no arguments, and one whose prompt doesn't name it.
skill="$WORK/skills/widget"
mkdir -p "$skill/agents" "$skill/tests/evals/repo-case/graders" "$skill/tests/evals/plain-case/graders" "$skill/tests/evals/free-case/graders"
printf -- '---\nname: widget\ndescription: Widget.\n---\nBody\n' > "$skill/SKILL.md"
echo 'interface: {}' > "$skill/agents/openai.yaml"
echo 'true' > "$skill/tests/scripts.test.sh"
for c in repo-case plain-case free-case; do
  printf -- '---\nmax_turns: 5\n---\n\n/widget do the %s thing\n' "$c" > "$skill/tests/evals/$c/prompt.md"
  printf -- '---\ntype: regex\ntarget: last_message\npattern: %s\nweight: 1\n---\n\nThe reply says\n%s.\n' "$c" "$c" > "$skill/tests/evals/$c/graders/01-says.md"
done
# An llm grader, on the skill's allowlist with its reason.
printf -- '---\ntype: llm\nfocus: last_message\nweight: 1\n---\n\nThe reply reads well.\n' > "$skill/tests/evals/plain-case/graders/02-reads-well.md"
printf '# llm graders\n\nplain-case/02-reads-well.md: taste, which no pattern can check\n' > "$skill/tests/evals/llm-graders.txt"
printf 'schema_version: "1.1"\nname: repo-case\nexpected_outcome: |\n  x\ncontext:\n  scaffold_script: place-files.sh\n' > "$skill/tests/evals/repo-case/case.yaml"
printf 'schema_version: "1.1"\nname: plain-case\nexpected_outcome: |\n  x\n' > "$skill/tests/evals/plain-case/case.yaml"
printf -- '---\nmax_turns: 5\n---\n\n/widget\n' > "$skill/tests/evals/plain-case/prompt.md"
printf 'schema_version: "1.1"\nname: free-case\nexpected_outcome: |\n  x\n' > "$skill/tests/evals/free-case/case.yaml"
printf -- '---\nmax_turns: 5\n---\n\nPlease tidy\nthe widgets.\n' > "$skill/tests/evals/free-case/prompt.md"
cat > "$skill/tests/evals/repo-case/place-files.sh" <<'EOF'
#!/usr/bin/env bash
set -eu
git init -q -b main .
echo hi > a.txt
git add -A && git -c user.name=f -c user.email=f@f commit -qm base
EOF
printf 'echo "files: $(ls | tr "\\n" " ")"\necho made-by-check > check-was-here\nexit 3\n' > "$skill/tests/evals/repo-case/post-check.sh"
mkdir -p "$skill/tests/evals/results"

echo "check-evals.py"
# ce <skill-dir> — check-evals.py's lines in $CE, its exit status in $RC.
ce() { RC=0; CE="$(python3 "$CHECK" "$1" 2>&1)" || RC=$?; }
mkdir -p "$skill/tests/evals/benchmarks"
# repo-case also loads a skill beside widget, as review-loop's cases load
# test-first-code-review.
mkdir -p "$WORK/skills/helper" && printf -- '---\nname: helper\ndescription: H.\n---\n' > "$WORK/skills/helper/SKILL.md"
printf 'plugins: [../../.., ../../../../helper]\n' >> "$skill/tests/evals/repo-case/case.yaml"
ce "$skill"
check "a model-invoked skill's cases all load, results/ and benchmarks/ skipped, its allowlisted llm grader too" \
  '[ "$RC" -eq 0 ] && [ "$(printf "%s\n" "$CE" | grep -c "^ok|")" = 5 ] && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
# bad_after <what> <setup> <want> — copy the skill, break it with <setup>
# (run inside the copy), and check exactly one bad line, containing <want>.
bad_after() {
  local copy="$WORK/ce-$pass-$fail/widget"
  mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
  (cd "$copy" && eval "$2")
  ce "$copy"
  # check evals its condition in its own frame, where $3 is its failure text:
  # hand it <want> by name instead.
  WANT="$3"
  check "$1" '[ "$RC" -eq 1 ] && [ "$(printf "%s\n" "$CE" | grep -c "^bad|")" = 1 ] && printf "%s\n" "$CE" | grep "^bad|" | grep -qF -- "$WANT"' "exit $RC, want \"$3\": $CE"
}
bad_after "a user-invoked skill's prompt must invoke it" \
  "printf -- '---\nname: widget\ndescription: W.\ndisable-model-invocation: true\n---\n' > SKILL.md" \
  "free-case: loads|prompt doesn't invoke /widget"
bad_after "an unknown setting" "sed -i.bak 's/^max_turns: 5/runs: 1/' tests/evals/plain-case/prompt.md" "unknown settings ['runs']"
bad_after "an unquoted schema_version" "sed -i.bak 's/\"1.1\"/1.1/' tests/evals/free-case/case.yaml" "schema_version"
bad_after "a scaffold that isn't there" "rm tests/evals/repo-case/place-files.sh" "no place-files.sh beside case.yaml"
bad_after "a grader with no weight" "sed -i.bak '/^weight:/d' tests/evals/repo-case/graders/01-says.md" "needs a type and a numeric weight"
bad_after "a grader with no statement" "printf -- '---\ntype: llm\nweight: 1\n---\n' > tests/evals/repo-case/graders/01-says.md" "no statement"
# bad_after itself: the same break with a <want> no bad line holds fails it.
was_fail=$fail
bad_after "(self-test)" "sed -i.bak '/^weight:/d' tests/evals/repo-case/graders/01-says.md" "ZZZ-never-printed" >/dev/null
if [ "$fail" -eq $((was_fail + 1)) ]; then fail=$was_fail; ok "bad_after fails a want no bad line holds"
else fail=$was_fail; bad "bad_after fails a want no bad line holds" "it passed"; fi
# Graders that hold under claude plugin eval: none reads a file no eval
# run writes, an llm grader is on the allowlist and not windowed, and
# a regex uses only what JavaScript has.
for f in post-check.md repo-state.md changes.diff; do
  bad_after "a grader citing $f" "printf 'And %s shows it.\n' $f >> tests/evals/repo-case/graders/01-says.md" \
    "01-says.md: cites a file no eval run writes ($f)"
done
bad_after "an llm grader missing from the allowlist" \
  "printf -- '---\ntype: llm\nfocus: last_message\nweight: 1\n---\n\nThe reply is kind.\n' > tests/evals/repo-case/graders/02-kind.md" \
  "repo-case: loads|02-kind.md: an llm grader not in tests/evals/llm-graders.txt"
bad_after "an llm grader with no focus must be on the allowlist too" \
  "printf -- '---\ntype: llm\nweight: 1\n---\n\nThe reply is kind.\n' > tests/evals/repo-case/graders/02-kind.md" \
  "repo-case: loads|02-kind.md: an llm grader not in tests/evals/llm-graders.txt"
for focus in 'trace' '{ source: trace }' 'transcript' '{ source: file }'; do
  bad_after "an allowlisted llm grader with focus: $focus" \
    "sed -i.bak \"s/^focus: last_message/focus: $focus/\" tests/evals/plain-case/graders/02-reads-well.md" \
    "plain-case: loads|02-reads-well.md: an llm grader whose focus isn't last_message or a file: a trace, which focus: trace or none gives, the judge sees windowed"
done
# ok_after <what> <setup> — the same, and check it all still loads.
ok_after() {
  local copy="$WORK/ce-$pass-$fail/widget"
  mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
  (cd "$copy" && eval "$2")
  ce "$copy"
  check "$1" '[ "$RC" -eq 0 ] && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
}
for focus in '{ source: last_message }' '{ source: file, path: out.md }'; do
  ok_after "an allowlisted llm grader with focus: $focus" \
    "sed -i.bak \"s/^focus: last_message/focus: $focus/\" tests/evals/plain-case/graders/02-reads-well.md && rm tests/evals/plain-case/graders/02-reads-well.md.bak"
done
bad_after "an allowlisted llm grader with no focus" \
  "sed -i.bak '/^focus: last_message/d' tests/evals/plain-case/graders/02-reads-well.md" \
  "plain-case: loads|02-reads-well.md: an llm grader whose focus isn't last_message or a file: a trace, which focus: trace or none gives, the judge sees windowed"
bad_after "an allowlist line for a grader that isn't there" \
  "echo 'free-case/02-gone.md: taste' >> tests/evals/llm-graders.txt" "llm-graders.txt|free-case/02-gone.md is not an llm grader"
bad_after "an allowlist line for a grader that isn't llm" \
  "echo 'free-case/01-says.md: taste' >> tests/evals/llm-graders.txt" "llm-graders.txt|free-case/01-says.md is not an llm grader"
bad_after "an allowlist line with no reason" \
  "echo 'free-case/01-says.md:' >> tests/evals/llm-graders.txt" "llm-graders.txt|line 4: not <case>/<grader file>: <reason>"
bad_after "an allowlist line listed twice" \
  "echo 'plain-case/02-reads-well.md: taste' >> tests/evals/llm-graders.txt" "llm-graders.txt|line 4: plain-case/02-reads-well.md listed twice"
for p in '\\Aplain' 'plain\\Z' 'plain\\z' '(?P<x>plain)' '(?P=x)' '(?s)plain' '(?i:plain)'; do
  bad_after "a regex pattern with $p, which JavaScript lacks" \
    "sed -i.bak 's/^pattern: .*/pattern: '\''$p'\''/' tests/evals/plain-case/graders/01-says.md" \
    "plain-case: loads|01-says.md: a regex with syntax JavaScript lacks"
done
bad_after "a tool_used input_match JavaScript lacks" \
  "printf -- '---\ntype: tool_used\ntool: Bash\ninput_match: \\\\Agit\nmax: 0\nweight: 1\n---\n\nNo git.\n' > tests/evals/repo-case/graders/03-no-git.md" \
  "repo-case: loads|03-no-git.md: a regex with syntax JavaScript lacks"
bad_after "a tool_order step's input_match JavaScript lacks" \
  "printf -- '---\ntype: tool_order\nbefore: {tool: Bash, input_match: \x27(?s)test\x27}\nafter: Read\nweight: 1\n---\n\nTests first.\n' > tests/evals/repo-case/graders/03-order.md" \
  "repo-case: loads|03-order.md: a regex with syntax JavaScript lacks"
# An escaped backslash before A is a literal backslash and an A, which
# JavaScript reads the same way; so are lookbehinds and a flags key.
copy="$WORK/ce-js/widget"
mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
printf -- '---\ntype: regex\ntarget: trace\nflags: is\npattern: '\''C:\\\\Apps|(?<!x)(?:plain)'\''\nweight: 1\n---\n\nSays it.\n' > "$copy/tests/evals/plain-case/graders/03-js.md"
ce "$copy"
check "a regex JavaScript reads the same way passes" '[ "$RC" -eq 0 ] && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
bad_after "plugins that leave out the skill itself" \
  "sed -i.bak 's|^plugins: .*|plugins: [../../../../helper]|' tests/evals/repo-case/case.yaml" "plugins leaves out widget itself"
bad_after "a plugins entry that isn't a skill beside it" \
  "sed -i.bak 's|^plugins: .*|plugins: [../../.., ../../../../nowhere]|' tests/evals/repo-case/case.yaml" "plugins entry ../../../../nowhere isn't a skill beside widget, or a plugin in the case's folder"
bad_after "a plugins entry inside the skill" \
  "sed -i.bak 's|^plugins: .*|plugins: [../../.., ../..]|' tests/evals/repo-case/case.yaml" "plugins entry ../.. isn't a skill beside widget, or a plugin in the case's folder"
# A test-only plugin in the case's own folder loads too, as review-loop's
# stop-hook case loads a Stop hook; one with no manifest, or outside the case,
# doesn't.
bad_after "a case-local plugin with no manifest" \
  "mkdir -p tests/evals/repo-case/hook && sed -i.bak 's|^plugins: .*|plugins: [../../.., hook]|' tests/evals/repo-case/case.yaml" \
  "plugins entry hook isn't a skill beside widget, or a plugin in the case's folder"
bad_after "a plugin in another case's folder" \
  "mkdir -p tests/evals/plain-case/hook/.claude-plugin && echo '{\"name\":\"hook\"}' > tests/evals/plain-case/hook/.claude-plugin/plugin.json && sed -i.bak 's|^plugins: .*|plugins: [../../.., ../plain-case/hook]|' tests/evals/repo-case/case.yaml" \
  "plugins entry ../plain-case/hook isn't a skill beside widget, or a plugin in the case's folder"
copy="$WORK/ce-local/widget"
mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
mkdir -p "$copy/tests/evals/repo-case/hook/.claude-plugin" && echo '{"name":"hook"}' > "$copy/tests/evals/repo-case/hook/.claude-plugin/plugin.json"
sed -i.bak 's|^plugins: .*|plugins: [../../.., ../../../../helper, hook]|' "$copy/tests/evals/repo-case/case.yaml"
ce "$copy"
check "a plugin with a manifest in the case's own folder loads beside the skills" '[ "$RC" -eq 0 ] && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
bad_after "plugins that aren't a list" \
  "sed -i.bak 's|^plugins: .*|plugins: ../../..|' tests/evals/repo-case/case.yaml" "plugins isn't a list of paths"
bad_after "a case named for something the CLI keeps" "mv tests/evals/plain-case tests/evals/files && sed -i.bak 's/plain-case/files/' tests/evals/files/case.yaml tests/evals/llm-graders.txt" "bad case name"
# The complete rate's retired cases: each line `<case>: <why>`, once, naming
# a case with an outcome check, a post-check.sh with a baseline-prompt.md.
copy="$WORK/ce-retired/widget"
mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
echo 'Do the repo-case thing.' > "$copy/tests/evals/repo-case/baseline-prompt.md"
printf '# retired\n\nrepo-case: 10/10 without the skill\n' > "$copy/tests/evals/complete-rate-retired.txt"
ce "$copy"
check "a retired case with an outcome check passes, its own ok line" \
  '[ "$RC" -eq 0 ] && printf "%s\n" "$CE" | grep -qx "ok|complete-rate-retired.txt" && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
retired_after() {
  local copy="$WORK/ce-$pass-$fail/widget"
  mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
  echo 'Do the repo-case thing.' > "$copy/tests/evals/repo-case/baseline-prompt.md"
  printf 'repo-case: 10/10 without the skill\n' > "$copy/tests/evals/complete-rate-retired.txt"
  printf '%s\n' "$2" >> "$copy/tests/evals/complete-rate-retired.txt"
  ce "$copy"
  WANT="$3"
  check "$1" '[ "$RC" -eq 1 ] && [ "$(printf "%s\n" "$CE" | grep -c "^bad|")" = 1 ] && printf "%s\n" "$CE" | grep "^bad|" | grep -qF -- "$WANT"' "exit $RC, want \"$3\": $CE"
}
retired_after "a retired line with no why" "free-case:" "complete-rate-retired.txt|line 2 is not \`<case>: <why>\`"
retired_after "a retired line with no colon" "free-case" "complete-rate-retired.txt|line 2 is not \`<case>: <why>\`"
retired_after "a retired case listed twice" "repo-case: again" "complete-rate-retired.txt|repo-case is listed twice"
retired_after "a retired case that isn't one" "gone-case: 10/10" "complete-rate-retired.txt|gone-case is not a case of this skill"
retired_after "a retired results/ directory" "results: 10/10" "complete-rate-retired.txt|results is not a case of this skill"
retired_after "a retired case with no outcome check" "plain-case: 10/10" "complete-rate-retired.txt|plain-case has no outcome check to retire"
# repo-case's post-check.sh alone, its baseline prompt gone, is claude plugin
# eval's own check, no outcome check.
copy="$WORK/ce-retired-alone/widget"
mkdir -p "$(dirname "$copy")" && cp -R "$skill" "$copy" && cp -R "$WORK/skills/helper" "$(dirname "$copy")/"
printf 'repo-case: 10/10 without the skill\n' > "$copy/tests/evals/complete-rate-retired.txt"
ce "$copy"
check "a retired case with a post-check.sh alone" \
  '[ "$RC" -eq 1 ] && [ "$(printf "%s\n" "$CE" | grep -c "^bad|")" = 1 ] && printf "%s\n" "$CE" | grep -qxF "bad|complete-rate-retired.txt|repo-case has no outcome check to retire"' "exit $RC: $CE"
mkdir -p "$WORK/none/widget/tests/evals" && cp "$skill/SKILL.md" "$WORK/none/widget/"
ce "$WORK/none/widget"
check "no cases is bad, exit 1" '[ "$RC" -eq 1 ] && [ "$CE" = "bad|at least one case|no case folders" ]' "exit $RC: $CE"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
