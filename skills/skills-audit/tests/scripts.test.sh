#!/usr/bin/env bash
# Tests for skills/skills-audit/scripts/: prepare.py, collect.py,
# check-evals.py, and find-skill-creator.sh. Offline: a made-up skill with two eval cases, and a
# made-up skill-creator under a throwaway $HOME.
#
#   bash skills/skills-audit/tests/scripts.test.sh
set -uo pipefail

SCRIPTS="$(cd "$(dirname "$0")/../scripts" && pwd)"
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
old="$WORK/old/widget"
mkdir -p "$old"
printf -- '---\nname: widget\ndescription: Old.\n---\nOld body\n' > "$old/SKILL.md"

echo "prepare.py"
base="$WORK/base"
out="$(python3 "$SCRIPTS/prepare.py" "$skill" "$base" 1 --old "$old" 2>&1)"; rc=$?
ws="$base/widget-workspace"
it="$ws/iteration-1"
check "exits 0" '[ "$rc" -eq 0 ]' "exit $rc: $out"
# Everything below works in the run dirs prepare.py writes. Without them each
# path reads as empty, and git and mkdir would act on the current directory.
if [ "$rc" -ne 0 ]; then echo; echo "$pass passed, $fail failed (prepare.py failed; the rest needs its output)"; exit 1; fi
runs="$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))))' "$it/runs.json" 2>&1)"
check "one run per case and config, results/ skipped" '[ "$runs" = 6 ]' "$runs runs"
check "prints runs.json" '[ "$(printf "%s" "$out" | python3 -c "import json,sys; print(len(json.load(sys.stdin)))")" = 6 ]' "$out"
field() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$it/$1/$2/run.json" "$3"; }
check "snapshot of the skill, without tests/" '[ -f "$ws/skill-snapshot/SKILL.md" ] && [ ! -e "$ws/skill-snapshot/tests" ]' "$(ls -A "$ws/skill-snapshot")"
new_copy="$(field repo-case with_skill skill_path)"
old_copy="$(field repo-case old_skill skill_path)"
check "with_skill reads a copy of the skill, without tests/" \
  'grep -q "^Body$" "$new_copy/SKILL.md" && [ ! -e "$new_copy/tests" ] && [ "$(basename "$new_copy")" = widget ]' "$new_copy"
check "old_skill reads a copy of the snapshot given" 'grep -q "^Old body$" "$old_copy/SKILL.md"' "$old_copy"
project="$(field repo-case with_skill project)"
check "the scaffold built the project" '[ "$(git -C "$project" log --format=%s)" = base ]' "$(ls -A "$project")"
check "start HEAD is recorded" '[ "$(field repo-case with_skill start_head)" = "$(git -C "$project" rev-parse HEAD)" ]' "$(field repo-case with_skill start_head)"
check "a case with no scaffold gets an empty project and no HEAD" \
  '[ -z "$(ls -A "$(field plain-case with_skill project)")" ] && [ "$(field plain-case with_skill start_head)" = None ]' "$(field plain-case with_skill start_head)"
check "each config of a case gets its own project" '[ "$project" != "$(field repo-case old_skill project)" ]' "$project"
check "arguments are the prompt after /widget" '[ "$(field repo-case with_skill arguments)" = "do the repo-case thing" ]' "$(field repo-case with_skill arguments)"
paths="$(python3 -c 'import json,sys; [print(r[k]) for r in json.load(open(sys.argv[1])) for k in ("skill_path","run_dir","project","reply","tmp")]' "$it/runs.json")"
check "no path a run sees names its case or the workspace" '! printf "%s" "$paths" | grep -Eq "repo-case|plain-case|free-case|workspace|iteration"' "$paths"
check "start files list the scaffold's files, not .git" '[ "$(python3 -c "import json,sys; print(\" \".join(json.load(open(sys.argv[1]))[\"start_files\"]))" "$it/repo-case/with_skill/run.json")" = "a.txt" ]' "$(cat "$it/repo-case/with_skill/run.json")"
eprompt() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["executor_prompt"])' "$it/$1/with_skill/run.json"; }
p="$(eprompt repo-case)"
check "the executor prompt names the run's own paths and the arguments" \
  'printf "%s\n" "$p" | grep -qxF -- "- Skill path: $new_copy — read its SKILL.md and follow it." && printf "%s\n" "$p" | grep -qxF "  /widget do the repo-case thing" && printf "%s\n" "$p" | grep -qxF "  So \`\$ARGUMENTS\` in the skill is: do the repo-case thing" && printf "%s\n" "$p" | grep -qF "Save outputs to: $(field repo-case with_skill reply)"' "$p"
p="$(eprompt plain-case)"
check "with no arguments, the executor prompt says \$ARGUMENTS is empty" 'printf "%s\n" "$p" | grep -qxF "  So \`\$ARGUMENTS\` in the skill is empty."' "$p"
p="$(eprompt free-case)"
check "a prompt that doesn't name the skill has no \$ARGUMENTS line, and keeps its lines" \
  '! printf "%s\n" "$p" | grep -q "ARGUMENTS" && printf "%s\n" "$p" | grep -qxF "  Please tidy" && printf "%s\n" "$p" | grep -qxF "  the widgets."' "$p"
meta="$(python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); print(m["eval_name"], "|", m["prompt"], "|", m["assertions"])' "$it/repo-case/eval_metadata.json")"
check "eval_metadata.json has name, prompt, and assertions joined to one line" \
  "[ \"\$meta\" = \"repo-case | /widget do the repo-case thing | ['The reply says repo-case.']\" ]" "$meta"
out="$(python3 "$SCRIPTS/prepare.py" "$skill" "$base" 1 2>&1)"; rc=$?
check "refuses an iteration that exists" '[ "$rc" -ne 0 ] && printf "%s" "$out" | grep -q "pick the next iteration"' "exit $rc: $out"

echo "collect.py"
run_dir="$(field repo-case with_skill run_dir)"
echo "the reply" > "$run_dir/reply.md"
echo new > "$project/left.txt"
echo edited >> "$project/a.txt"
cat > "$WORK/t.jsonl" <<'EOF'
{"type":"user","message":{"role":"user","content":"go"}}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"ls -la"}}]}}
{"type":"user","message":{"content":[{"type":"tool_result","content":[{"type":"text","text":"a.txt"}]}]}}
{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"file_path":"/x/a.txt"}}]}}
not json
{"type":"assistant","message":{"content":[{"type":"text","text":"Done."}]}}
EOF
out="$(python3 "$SCRIPTS/collect.py" "$it" repo-case with_skill --tokens 1234 --ms 5600 --transcript "$WORK/t.jsonl" 2>&1)"; rc=$?
d="$it/repo-case/with_skill"
check "exits 0 and summarises" '[ "$rc" -eq 0 ] && [ "$out" = "repo-case/with_skill: reply found, HEAD unchanged, post-check FAILED, 2 tool calls" ]' "exit $rc: $out"
check "changes.diff shows an edited tracked file and an untracked one in full" \
  'grep -q "^+edited$" "$d/outputs/changes.diff" && grep -q "^+++ b/left.txt$" "$d/outputs/changes.diff" && grep -q "^+new$" "$d/outputs/changes.diff"' "$(cat "$d/outputs/changes.diff" 2>&1)"
check "post-check runs in a copy: its output and exit are recorded, the project is untouched" \
  'grep -q "^Exit: 3$" "$d/outputs/post-check.md" && grep -q "files: a.txt left.txt" "$d/outputs/post-check.md" && [ ! -e "$project/check-was-here" ]' "$(cat "$d/outputs/post-check.md" 2>&1)"
check "copies the reply" '[ "$(cat "$d/outputs/reply.md")" = "the reply" ]' "$(cat "$d/outputs/reply.md" 2>&1)"
check "repo-state shows what the run left" 'grep -q "^?? left.txt$" "$d/outputs/repo-state.md" && grep -q "(unchanged)" "$d/outputs/repo-state.md"' "$(cat "$d/outputs/repo-state.md" 2>&1)"
check "a case without post-check.sh records none" '[ "$(field plain-case with_skill post_check)" = None ]' "$(field plain-case with_skill post_check)"
check "transcript lists tool calls in order, with results" \
  'grep -q "^## 1. Bash$" "$d/transcript.md" && grep -q "^ls -la$" "$d/transcript.md" && grep -q "^a.txt$" "$d/transcript.md" && grep -q "^## 2. Read$" "$d/transcript.md" && grep -q "^> Done.$" "$d/transcript.md"' "$(cat "$d/transcript.md" 2>&1)"
check "timing.json from the notice" \
  '[ "$(python3 -c "import json,sys; t=json.load(open(sys.argv[1])); print(t[\"total_tokens\"], t[\"duration_ms\"], t[\"total_duration_seconds\"])" "$d/timing.json")" = "1234 5600 5.6" ]' "$(cat "$d/timing.json" 2>&1)"
old_project="$(field repo-case old_skill project)"
git -C "$old_project" -c user.name=x -c user.email=x@x commit -q --allow-empty -m oops
out="$(python3 "$SCRIPTS/collect.py" "$it" repo-case old_skill --tokens 1 --ms 1 2>&1)"
check "flags a moved HEAD, a missing reply, and no transcript" \
  '[ "$out" = "repo-case/old_skill: reply MISSING, HEAD CHANGED, post-check FAILED, no transcript" ] && grep -q "(CHANGED)" "$it/repo-case/old_skill/outputs/repo-state.md"' "$out"
out="$(python3 "$SCRIPTS/collect.py" "$it" plain-case with_skill --tokens 1 --ms 1 2>&1)"
check "a project that isn't a repo gets project-state, not repo-state" \
  '[ "$out" = "plain-case/with_skill: reply MISSING, files unchanged, no transcript" ] && [ ! -e "$it/plain-case/with_skill/outputs/repo-state.md" ] && grep -q "^- Created: none$" "$it/plain-case/with_skill/outputs/project-state.md"' "$out"
mkdir -p "$(field free-case with_skill project)/sub" && echo x > "$(field free-case with_skill project)/sub/made.py"
echo y > "$(field free-case with_skill tmp)/probe.csv"
out="$(python3 "$SCRIPTS/collect.py" "$it" free-case with_skill --tokens 1 --ms 1 2>&1)"
check "project-state names a file the run created" \
  '[ "$out" = "free-case/with_skill: reply MISSING, files CHANGED, no transcript" ] && grep -qF -- "- Created: \`sub/made.py\`" "$it/free-case/with_skill/outputs/project-state.md"' "$out"
check "state files list what the run left in its temp directory" \
  'grep -qF -- "- Left in the temp directory: \`probe.csv\`" "$it/free-case/with_skill/outputs/project-state.md" && grep -qF -- "- Left in the temp directory: nothing" "$it/plain-case/with_skill/outputs/project-state.md" && grep -qF -- "- Left in the temp directory: nothing" "$it/repo-case/with_skill/outputs/repo-state.md"' "$(cat "$it/free-case/with_skill/outputs/project-state.md")"

echo "check-evals.py"
# ce <skill-dir> — check-evals.py's lines in $CE, its exit status in $RC.
ce() { RC=0; CE="$(python3 "$SCRIPTS/check-evals.py" "$1" 2>&1)" || RC=$?; }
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
  check "$1" '[ "$RC" -eq 1 ] && [ "$(printf "%s\n" "$CE" | grep -c "^bad|")" = 1 ] && printf "%s\n" "$CE" | grep "^bad|" | grep -qF "$3"' "exit $RC: $CE"
}
bad_after "a user-invoked skill's prompt must invoke it" \
  "printf -- '---\nname: widget\ndescription: W.\ndisable-model-invocation: true\n---\n' > SKILL.md" \
  "free-case: loads|prompt doesn't invoke /widget"
bad_after "an unknown setting" "sed -i.bak 's/^max_turns: 5/runs: 1/' tests/evals/plain-case/prompt.md" "unknown settings ['runs']"
bad_after "an unquoted schema_version" "sed -i.bak 's/\"1.1\"/1.1/' tests/evals/free-case/case.yaml" "schema_version"
bad_after "a scaffold that isn't there" "rm tests/evals/repo-case/place-files.sh" "no place-files.sh beside case.yaml"
bad_after "a grader with no weight" "sed -i.bak '/^weight:/d' tests/evals/repo-case/graders/01-says.md" "needs a type and a numeric weight"
bad_after "a grader with no statement" "printf -- '---\ntype: llm\nweight: 1\n---\n' > tests/evals/repo-case/graders/01-says.md" "no statement"
# Graders that hold under claude plugin eval: none reads a file only
# collect.py writes, an llm grader is on the allowlist and not windowed, and
# a regex uses only what JavaScript has.
for f in post-check.md repo-state.md changes.diff; do
  bad_after "a grader citing $f" "printf 'And %s shows it.\n' $f >> tests/evals/repo-case/graders/01-says.md" \
    "01-says.md: cites a file only collect.py writes ($f)"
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
mkdir -p "$WORK/none/widget/tests/evals" && cp "$skill/SKILL.md" "$WORK/none/widget/"
ce "$WORK/none/widget"
check "no cases is bad, exit 1" '[ "$RC" -eq 1 ] && [ "$CE" = "bad|at least one case|no case folders" ]' "exit $RC: $CE"

echo "find-skill-creator.sh"
fake_home="$WORK/home"
sc="$fake_home/.claude/skills/x/skill-creator"
mkdir -p "$sc/agents" "$sc/scripts" "$sc/eval-viewer"
find_sc() { SKILL_CREATOR_SEARCH="$WORK/empty:$fake_home/.claude/skills" bash "$SCRIPTS/find-skill-creator.sh" 2>&1; }
touch "$sc/agents/grader.md" "$sc/scripts/aggregate_benchmark.py"
rc=0; got="$(find_sc)" || rc=$?
check "an incomplete skill-creator isn't used" '[ "$rc" -eq 1 ] && [ -z "$got" ]' "exit $rc: $got"
touch "$sc/eval-viewer/generate_review.py"
got="$(find_sc)"
check "finds a complete one, skipping a missing search root" '[ "$got" = "$(cd "$sc" && pwd)" ]' "$got"
got="$(SKILL_CREATOR="$sc" SKILL_CREATOR_SEARCH="$WORK/empty" bash "$SCRIPTS/find-skill-creator.sh")"
check "\$SKILL_CREATOR wins" '[ "$got" = "$(cd "$sc" && pwd)" ]' "$got"
rc=0; SKILL_CREATOR="$WORK/nowhere" bash "$SCRIPTS/find-skill-creator.sh" >/dev/null || rc=$?
check "a bad \$SKILL_CREATOR exits 1" '[ "$rc" -eq 1 ]' "exit $rc"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
