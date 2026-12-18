#!/usr/bin/env bash
# Tests for check-evals.py, the check every skill's tests/evals.test.sh, and
# every suite's, runs on its eval cases. Offline: a made-up skill `widget`
# with three eval cases, a skill `helper` beside it, and a made-up suite
# `pair` of the two, each check broken in a copy in turn.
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
# An outcome case, one with a post-check.sh and a baseline-prompt.md, states
# its kind in its post-check.sh's opening comment (docs/writing-cases.md).
# widget keeps no outcome case, as #168 relies on: repo-case's post-check.sh
# is claude plugin eval's own check alone. Each copy below makes repo-case an
# outcome case, its post-check.sh opening with the lines given.
check "widget keeps no outcome case" '[ -f "$skill/tests/evals/repo-case/post-check.sh" ] && [ -z "$(find "$skill" -name baseline-prompt.md)" ]' \
  "$(find "$skill" -name baseline-prompt.md)"
# outcome <line>... — make repo-case an outcome case, its post-check.sh's
# opening lines those given; run inside a copy, as bad_after's setup is.
outcome() { printf 'Do the thing.\n' > tests/evals/repo-case/baseline-prompt.md
  { echo '#!/usr/bin/env bash'; printf '%s\n' "$@"; echo 'exit 0'; } > tests/evals/repo-case/post-check.sh; }
for kind in fault task; do
  ok_after "an outcome case that states it is a $kind case loads" "outcome '# The outcome check of repo-case,' '# a $kind case: the reply must say so.'"
done
ok_after "a kind statement anywhere in the opening comment" "outcome '# The outcome check.' '#' '# a fault case:' '# what it wants.'"
bad_after "an outcome case that states no kind" "outcome '# The outcome check of repo-case.'" \
  "repo-case: loads|post-check.sh states no kind"
bad_after "an outcome case with no opening comment" "outcome 'true'" "repo-case: loads|post-check.sh states no kind"
bad_after "a statement after the opening comment doesn't count" "outcome 'true' '# a control case: too late.'" \
  "repo-case: loads|post-check.sh states no kind"
for typo in "# a contrl case: the reply must say so." "# A control case: the reply must say so." "# a control-case: the reply must say so." "# an control case: the reply must say so." "#  a control case: the reply must say so." "# a control case the reply must say so."; do
  bad_after "a mistyped kind statement, $typo" "outcome '$typo'" "repo-case: loads|post-check.sh: a mistyped kind statement"
done
bad_after "a mistyped statement beside a right one" "outcome '# a fault case: one.' '# a contrl case: two.'" \
  "repo-case: loads|post-check.sh: a mistyped kind statement '# a contrl case: two.'"
bad_after "two kinds" "outcome '# a control case: one.' '# a fault case: two.'" \
  "repo-case: loads|post-check.sh states its kind 2 times (control, fault)"
bad_after "the same kind twice" "outcome '# a control case: one.' '# a control case: two.'" \
  "repo-case: loads|post-check.sh states its kind 2 times (control, control)"
# A skill whose outcome cases are all controls has nothing left in its
# complete rate gap: one line naming it. A fault case beside the control is
# enough to pass; widget itself, with no outcome case, passed above.
bad_after "a skill whose one outcome case is a control" "outcome '# a control case: the reply must say so.'" \
  "bad|not all controls|widget: its outcome cases, repo-case, are all controls"
ok_after "a fault case beside that control loads" "outcome '# a control case: the reply must say so.' && cp -R tests/evals/repo-case tests/evals/fault-case &&
  sed -i.bak 's/^name: repo-case/name: fault-case/' tests/evals/fault-case/case.yaml &&
  sed -i.bak 's/# a control case:/# a fault case:/' tests/evals/fault-case/post-check.sh && rm tests/evals/fault-case/*.bak"

# A skill's case is one turn: a turns/ folder in one is refused.
bad_after "a skill's case with a turns/ folder" \
  "mkdir -p tests/evals/plain-case/turns && printf 'again\n' > tests/evals/plain-case/turns/02-again.md" \
  "plain-case: loads|a turns/ folder"

# A made-up suite, `pair`, beside the skills: a set of widget, user-invoked
# here, and helper, model-invoked, with one case of three turns.
suiterepo="$WORK/suiterepo"
mkdir -p "$suiterepo/skills"
cp -R "$skill" "$suiterepo/skills/widget"
printf -- '---\nname: widget\ndescription: W.\ndisable-model-invocation: true\n---\n' > "$suiterepo/skills/widget/SKILL.md"
cp -R "$WORK/skills/helper" "$suiterepo/skills/helper"
suite="$suiterepo/suites/pair"
sc="$suite/tests/evals/three-turns"
mkdir -p "$sc/turns"
printf 'schema_version: "1.1"\nname: three-turns\nexpected_outcome: |\n  x\nplugins:\n  - ../../../../../skills/widget\n  - ../../../../../skills/helper\n' > "$sc/case.yaml"
printf -- '---\nmax_turns: 5\n---\n\n/widget first\n' > "$sc/prompt.md"
printf 'Do it all.\n' > "$sc/baseline-prompt.md"
printf '#!/usr/bin/env bash\n# a task case: the tree holds the thing.\nexit 0\n' > "$sc/post-check.sh"
printf 'second, in plain words\n' > "$sc/turns/02-plain.md"
printf '/widget third\n' > "$sc/turns/03-again.md"
ce "$suite"
check "a suite of two skills with a three-turn case loads" \
  '[ "$RC" -eq 0 ] && [ "$(printf "%s\n" "$CE" | grep -c "^ok|")" = 2 ] && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
# suite_after <what> <setup> [<want>] — copy the suite's repo, change it with
# <setup> (run inside the copy of the case), and check exactly one bad line
# holding <want>, or, with no <want>, that it still loads.
suite_after() {
  local copy="$WORK/sc-$pass-$fail"
  cp -R "$suiterepo" "$copy"
  (cd "$copy/suites/pair/tests/evals/three-turns" && eval "$2")
  ce "$copy/suites/pair"
  if [ $# -lt 3 ]; then
    check "$1" '[ "$RC" -eq 0 ] && ! printf "%s" "$CE" | grep -q "^bad"' "exit $RC: $CE"
  else
    WANT="$3"
    check "$1" '[ "$RC" -eq 1 ] && [ "$(printf "%s\n" "$CE" | grep -c "^bad|")" = 1 ] && printf "%s\n" "$CE" | grep "^bad|" | grep -qF -- "$WANT"' "exit $RC, want \"$3\": $CE"
  fi
}
# hooks_plugin [<extra>] — a test-only plugin `env` in the case's folder,
# holding a manifest and a Stop hook, listed under plugins:.
hooks_plugin() { mkdir -p env/.claude-plugin env/hooks && echo '{"name":"env","description":"d"}' > env/.claude-plugin/plugin.json
  echo '{"hooks":{}}' > env/hooks/hooks.json && echo 'true' > env/hooks/stop.sh && printf '  - env\n' >> case.yaml; }
suite_after "one skill only" "sed -i.bak '/helper/d' case.yaml && rm case.yaml.bak" "plugins lists 1 skill: a suite measures two or more"
suite_after "a test-only plugin with hooks only loads" "hooks_plugin"
suite_after "a test-only plugin holding a skill" \
  "hooks_plugin && mkdir -p env/skills/fake && printf -- '---\nname: fake\n---\n' > env/skills/fake/SKILL.md" "holds a skill"
suite_after "a test-only plugin holding commands/" \
  "hooks_plugin && mkdir -p env/commands && echo x > env/commands/go.md" "plugins entry env holds commands/go.md"
suite_after "a test-only plugin with no plugin.json" \
  "hooks_plugin && rm env/.claude-plugin/plugin.json" "plugins entry env has no .claude-plugin/plugin.json"
suite_after "a plugin.json key beyond name, version and description" \
  "hooks_plugin && echo '{\"name\":\"env\",\"skills\":\"./x\"}' > env/.claude-plugin/plugin.json" "beyond name, version and description"
suite_after "no baseline-prompt.md" "rm baseline-prompt.md" "no baseline-prompt.md"
suite_after "a turn invoking a skill not listed" "printf '/elsewhere go\n' > turns/02-plain.md" "turn 2 invokes /elsewhere, not a skill in plugins"
suite_after "a user-invoked skill no turn invokes" \
  "printf -- '---\nmax_turns: 5\n---\n\nfirst, in plain words\n' > prompt.md && printf 'third\n' > turns/03-again.md" \
  "no turn invokes /widget"
suite_after "a model-invoked skill needs no turn invoking it" "true"
suite_after "turn files not numbered from 02" "mv turns/02-plain.md turns/04-plain.md && mv turns/03-again.md turns/05-again.md" \
  "turns/ numbered 04, 05: from 02, with no gap"
suite_after "turn files with a gap" "mv turns/03-again.md turns/04-again.md" "turns/ numbered 02, 04: from 02, with no gap"
suite_after "a file in turns/ not named NN-few-words.md" "echo x > turns/notes.txt" "turns/notes.txt: not NN-few-words.md"
suite_after "an unknown setting" "sed -i.bak 's/^max_turns: 5/runs: 1/' prompt.md && rm prompt.md.bak" "unknown settings ['runs']"
suite_after "a named scaffold that doesn't exist" \
  "printf 'context:\n  scaffold_script: place-files.sh\n' >> case.yaml" "no place-files.sh beside case.yaml"
suite_after "no expected_outcome" "sed -i.bak '/expected_outcome/,/^  x/d' case.yaml && rm case.yaml.bak" "no expected_outcome"
suite_after "a malformed kind statement" \
  "printf '#!/usr/bin/env bash\n# a contrl case: the tree.\nexit 0\n' > post-check.sh" "post-check.sh: a mistyped kind statement"
suite_after "a suite case marked a control loads" \
  "printf '#!/usr/bin/env bash\n# a control case: the tree holds it already.\nexit 0\n' > post-check.sh"
suite_after "a suite needs no graders, and reads none" "mkdir graders && echo 'not a grader' > graders/x.md"
mkdir -p "$WORK/none/widget/tests/evals" && cp "$skill/SKILL.md" "$WORK/none/widget/"
ce "$WORK/none/widget"
check "no cases is bad, exit 1" '[ "$RC" -eq 1 ] && [ "$CE" = "bad|at least one case|no case folders" ]' "exit $RC: $CE"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
