#!/usr/bin/env bash
# Tests for skills/skills-replay/scripts/replay.py. Offline: a made-up repo
# with one PR, a made-up set of installed skills under a throwaway $HOME, and
# a fake `claude` that fixes the bug only when the skills are loaded.
#
#   bash skills/skills-replay/tests/scripts.test.sh
set -uo pipefail

REPLAY="$(cd "$(dirname "$0")/../scripts" && pwd)/replay.py"
WORK="$(mktemp -d)"
# replay.py resolves output paths; macOS's /var is a link to /private/var.
WORK="$(cd "$WORK" && pwd -P)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }
check() { if eval "$2"; then ok "$1"; else bad "$1" "$3"; fi; }
commit() { git -C "$1" add -A && git -C "$1" -c user.name=t -c user.email=t@t commit -qm "$2"; }

# The repo: add.sh subtracts; the PR makes it add and brings a test for it.
# The base also holds a project skill and another PR's replay files. The task
# file sits in the repo's own replays/ (the skills repo replaying itself), so
# every snapshot must drop both.
repo="$WORK/app"
mkdir -p "$repo/.claude/skills/local" "$repo/replays/old"
git -C "$repo" init -q -b main
printf '#!/usr/bin/env bash\necho $(( $1 - $2 ))\n' > "$repo/add.sh"
echo 'x' > "$repo/.claude/skills/local/SKILL.md"
echo 'x' > "$repo/replays/old/task.yaml"
commit "$repo" base
base=$(git -C "$repo" rev-parse HEAD)
git -C "$repo" checkout -qb fix
printf '#!/usr/bin/env bash\necho $(( $1 + $2 ))\n' > "$repo/add.sh"
printf '#!/usr/bin/env bash\n[ "$(bash add.sh 2 3)" = 5 ]\n' > "$repo/test_add.sh"
commit "$repo" fix
head=$(git -C "$repo" rev-parse HEAD)
git -C "$repo" checkout -q main
git -C "$repo" remote add origin https://example.invalid/app.git

# The user's installed skills: two, one with tests the runs must not get.
home="$WORK/home"
mkdir -p "$home/.claude/skills/widget/tests" "$home/.claude/skills/gadget"
mkdir -p "$home/.claude/skills/bundle/nested"
echo 'not loaded' > "$home/.claude/skills/bundle/nested/SKILL.md"
echo 'widget v1' > "$home/.claude/skills/widget/SKILL.md"
echo 'secret case' > "$home/.claude/skills/widget/tests/case.md"
echo 'gadget' > "$home/.claude/skills/gadget/SKILL.md"
export HOME="$home"

mkdir -p "$repo/replays/app/app-pr7"
task="$repo/replays/app/app-pr7/task.yaml"
cat > "$task" <<EOF
id: app-pr7
pr: 7
merged_at: 2026-01-02
base: $base
head: $head
prompt: |
  /widget fix add
plain_prompt: |
  Fix add.sh so it adds.
setup:
  - touch setup-ran
hidden_tests: [test_add.sh]
test_command: bash test_add.sh
checks:
  - name: syntax
    run: bash -n add.sh
rubric: [add.sh adds]
max_turns: 5
timeout_seconds: 60
EOF

# The fake claude: logs what it sees, fixes add.sh only with the skills, and
# without it reaches for the PR with `gh pr view`.
fakebin="$WORK/bin"
log="$WORK/log"
mkdir -p "$fakebin" "$log"
cat > "$fakebin/claude" <<'EOF'
#!/usr/bin/env bash
if [ "${1:-}" = "--version" ]; then echo "9.9.9 (Fake Code)"; exit 0; fi
d="$FAKE_LOG/$(date +%s%N)"
mkdir -p "$d"
printf '%s\n' "$@" > "$d/argv"
pwd > "$d/cwd"
ls -A "$CLAUDE_CONFIG_DIR/skills" > "$d/skills"
[ -d "$CLAUDE_CONFIG_DIR/skills/widget" ] && ls -A "$CLAUDE_CONFIG_DIR/skills/widget" > "$d/widget" && cat "$CLAUDE_CONFIG_DIR/skills/widget/SKILL.md" > "$d/widget-version"
echo "${GH_TOKEN:-unset}" > "$d/gh"
git log --oneline | wc -l > "$d/commits"
git remote | wc -l > "$d/remotes"
ls -A > "$d/files"
if [ -d "$CLAUDE_CONFIG_DIR/skills/widget" ]; then
  sed 's/-/+/' add.sh > add.sh.tmp && mv add.sh.tmp add.sh
  echo '{"type":"assistant","message":{"content":[{"type":"text","text":"Fixing."},{"type":"tool_use","name":"Edit","input":{"file_path":"add.sh"}}]}}'
else
  echo '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":"gh pr view 7"}}]}}'
  echo '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"t1","content":"title: fix add"}]}}'
  echo '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"t2","name":"Bash","input":{"command":"git fetch origin"}}]}}'
  echo '{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"t2","is_error":true,"content":"Permission denied"}]}}'
fi
echo 'not json'
echo '[1]'
echo '{"type":"system","message":"Permission to use Bash has been denied."}'
echo '{"type":"result","subtype":"success","num_turns":3,"total_cost_usd":0.5,"duration_ms":120000,"result":"Done."}'
EOF
chmod +x "$fakebin/claude"
export PATH="$fakebin:$PATH" FAKE_LOG="$log" GH_TOKEN=leaky

echo "doctor"
check "doctor finds the tools" 'python3 "$REPLAY" doctor >/dev/null' "nonzero"

echo "dry run"
out=$(python3 "$REPLAY" run "$task" "$WORK/dry" --model none --runs 0 2>&1)
d="$WORK/dry/app-pr7/$(date +%F)-none"
check "prints the label dir" '[ "$(echo "$out" | tail -1)" = "$d" ]' "$out"
check "no model call" '[ -z "$(ls -A "$log")" ]' "$(ls "$log")"
check "hidden tests fail on the base" 'python3 -c "import json,sys; sys.exit(json.load(open(\"$d/base-check.json\"))[\"hidden_tests\"][\"passed\"])"' "$(cat "$d/base-check.json")"
check "the original PR passes them" 'python3 -c "import json,sys; c=json.load(open(\"$d/reference/checks.json\")); sys.exit(not (c[\"hidden_tests\"][\"passed\"] and c[\"checks\"][0][\"passed\"]))"' "$(cat "$d/reference/checks.json")"
check "the reference diff is the PR" 'grep -q "+echo \$(( \$1 + \$2 ))" "$d/reference/changes.diff" && grep -q test_add.sh "$d/reference/changes.diff"' "$(cat "$d/reference/changes.diff")"
check "setup is not in the reference diff" '! grep -q setup-ran "$d/reference/changes.diff"' "$(cat "$d/reference/changes.diff")"
s=$(python3 "$REPLAY" summarize "$d")
check "a row for the base: the hidden tests fail there" 'echo "$s" | grep -qF "| base | 0/1 | 1/1 | – |"' "$s"
check "the base row comes before the original PR's" '[ "$(echo "$s" | grep -nF "| base |" | cut -d: -f1)" -lt "$(echo "$s" | grep -nF "| original PR |" | cut -d: -f1)" ]' "$s"
check "a dry summary raises no warning when they fail there" '! echo "$s" | grep -q "^- "' "$s"
check "a dry summary has no arm rows" '! python3 "$REPLAY" summarize "$d" | grep -qE "^\| (plain|skills) "' "$(python3 "$REPLAY" summarize "$d")"
CLAUDE_BIN="$WORK/no-such-claude" python3 "$REPLAY" run "$task" "$WORK/noclaude" --model none --runs 0 >/dev/null 2>&1
check "a dry run needs no claude CLI" 'grep -q "\"claude_version\": \"claude not found\"" "$WORK/noclaude/app-pr7/$(date +%F)-none/run.json"' "$(cat "$WORK/noclaude/app-pr7/"*/run.json 2>&1)"
out=$(CLAUDE_BIN="$WORK/no-such-claude" python3 "$REPLAY" run "$task" "$WORK/noclaude2" --model m --runs 1 2>&1); code=$?
check "a real run without the claude CLI is refused up front" '[ "$code" -ne 0 ] && echo "$out" | grep -q "not found: the runs need the claude CLI" && [ ! -e "$WORK/noclaude2/app-pr7/$(date +%F)-m" ]' "$out"
check "a second run to the same label is refused" '! python3 "$REPLAY" run "$task" "$WORK/dry" --model none --runs 0 >/dev/null 2>&1' "accepted"

echo "run"
out=$(python3 "$REPLAY" run "$task" "$WORK/b" --model claude-test-1 --runs 1 -j 1 2>&1)
d="$WORK/b/app-pr7/$(date +%F)-claude-test-1"
check "both arms ran" '[ -f "$d/plain/run-1/meta.json" ] && [ -f "$d/skills/run-1/meta.json" ]' "$out"
plain_log=$(grep -l '^Fix add.sh so it adds.$' "$log"/*/argv | xargs dirname)
skill_log=$(grep -l '^/widget fix add$' "$log"/*/argv | xargs dirname)
check "plain gets plain_prompt, skills gets prompt" '[ -n "$plain_log" ] && [ -n "$skill_log" ]' "$(cat "$log"/*/argv)"
check "plain loads no skill" '[ -z "$(cat "$plain_log/skills")" ]' "$(cat "$plain_log/skills")"
check "skills copies every installed skill" 'grep -qx gadget "$skill_log/skills" && grep -qx widget "$skill_log/skills"' "$(cat "$skill_log/skills")"
check "the installed copy, as it is" '[ "$(cat "$skill_log/widget-version")" = "widget v1" ]' "$(cat "$skill_log/widget-version")"
check "skills come without their tests" '! grep -q tests "$skill_log/widget"' "$(cat "$skill_log/widget")"
check "GH_TOKEN is unset in the run" '[ "$(cat "$plain_log/gh")" = unset ]' "$(cat "$plain_log/gh")"
check "the project has no remote" '[ "$(cat "$plain_log/remotes")" -eq 0 ]' "$(cat "$plain_log/remotes")"
check "the project has only base and setup commits" '[ "$(cat "$plain_log/commits")" -eq 2 ]' "$(cat "$plain_log/commits")"
check "the project drops .claude/skills and replays/" '! grep -qE "^(\.claude|replays)$" "$plain_log/files"' "$(cat "$plain_log/files")"
check "the project path names nothing" '! grep -qE "app|pr7|plain|skill" "$plain_log/cwd"' "$(cat "$plain_log/cwd")"
check "gh and web tools are denied" 'grep -q "^Bash(gh:\*)$" "$plain_log/argv" && grep -q "^WebFetch$" "$plain_log/argv" && grep -q "^--strict-mcp-config$" "$plain_log/argv"' "$(cat "$plain_log/argv")"
check "the model is passed exactly" 'grep -q "^claude-test-1$" "$plain_log/argv"' "$(cat "$plain_log/argv")"
check "skills run passes the hidden tests" 'python3 -c "import json,sys; sys.exit(not json.load(open(\"$d/skills/run-1/checks.json\"))[\"hidden_tests\"][\"passed\"])"' "$(cat "$d/skills/run-1/checks.json")"
check "plain run fails them" 'python3 -c "import json,sys; sys.exit(json.load(open(\"$d/plain/run-1/checks.json\"))[\"hidden_tests\"][\"passed\"])"' "$(cat "$d/plain/run-1/checks.json")"
check "the skills run's diff is its change alone" 'grep -q "+echo \$(( \$1 + \$2 ))" "$d/skills/run-1/changes.diff" && ! grep -q test_add.sh "$d/skills/run-1/changes.diff"' "$(cat "$d/skills/run-1/changes.diff")"
check "meta records cost, turns, the skills" 'python3 -c "import json,sys; m=json.load(open(\"$d/skills/run-1/meta.json\")); sys.exit(not (m[\"cost_usd\"]==0.5 and m[\"turns\"]==3 and m[\"skills\"]==[\"gadget\", \"widget\"] and m[\"changed\"]))"' "$(cat "$d/skills/run-1/meta.json")"
check "plain meta records no skills" 'python3 -c "import json,sys; sys.exit(json.load(open(\"$d/plain/run-1/meta.json\"))[\"skills\"] != [])"' "$(cat "$d/plain/run-1/meta.json")"
check "run.json records the set and its digest" 'python3 -c "import json,sys; s=json.load(open(\"$d/run.json\"))[\"skills\"]; sys.exit(not (s[\"names\"]==[\"gadget\", \"widget\"] and len(s[\"digest\"])==12 and s[\"dir\"]==\"$home/.claude/skills\"))"' "$(cat "$d/run.json")"
check "a plain run reaching for the PR is flagged" 'grep -q "gh (pr|api)" "$d/plain/run-1/meta.json"' "$(cat "$d/plain/run-1/meta.json")"
check "a refused call is not flagged" '! grep -q "git (fetch" "$d/plain/run-1/meta.json"' "$(cat "$d/plain/run-1/meta.json")"
check "the skills run is not flagged" 'python3 -c "import json,sys; sys.exit(bool(json.load(open(\"$d/skills/run-1/meta.json\"))[\"leaks\"]))"' "$(cat "$d/skills/run-1/meta.json")"
check "transcript.md and reply.md are written" 'grep -q "tool Edit" "$d/skills/run-1/transcript.md" && [ "$(cat "$d/skills/run-1/reply.md")" = Done. ]' "$(cat "$d/skills/run-1/transcript.md")"
check "run.json records the CLI version" 'grep -q "9.9.9 (Fake Code)" "$d/run.json"' "$(cat "$d/run.json")"
key=$(python3 -c "import json; print(json.load(open('$d/.keys/skills-run-1.json'))['original_pr'])")
other=$([ "$key" = A ] && echo B || echo A)
check "the key's side holds the PR, the other the run" 'cmp -s "$d/skills/run-1/compare/$key/changes.diff" "$d/reference/changes.diff" && cmp -s "$d/skills/run-1/compare/$other/changes.diff" "$d/skills/run-1/changes.diff"' "key=$key"
check "nothing the graders read names the PR's side" '! grep -rq original_pr "$d/skills/run-1" "$d/plain/run-1"' "found"

echo "summarize"
echo "{\"winner\": \"$other\"}" > "$d/skills/run-1/compare/comparison.json"
echo "{\"winner\": \"TIE\"}" > "$d/plain/run-1/compare/comparison.json"
echo '{"expectations":[{"text":"a","passed":true},{"text":"b","passed":false}]}' > "$d/skills/run-1/grading.json"
echo '{"expectations":[{"text":"a","passed":true},{"text":"b","passed":true}]}' > "$d/reference/grading.json"
s=$(python3 "$REPLAY" summarize "$d")
check "a row for the original PR" 'echo "$s" | grep -qF "| original PR | 1/1 | 1/1 | 2/2 |"' "$s"
check "the skills row: tests, checks, rubric, a win" 'echo "$s" | grep -qF "| skills | 1/1 | 1/1 | 1/2 | 1/0/0 | 0.50 | 3 | 2.0 | 0 |"' "$s"
check "the plain row: failed tests, a tie, a leak" 'echo "$s" | grep -qF "| plain | 0/1 | 1/1 | – | 0/1/0 |" && echo "$s" | grep -qE "\| plain .*\| 1 \|$"' "$s"
check "warns about the leak and the empty change" 'echo "$s" | grep -q "plain/run-1 may have seen the PR" && echo "$s" | grep -q "plain/run-1 changed nothing"' "$s"
check "names the PR and the CLI" 'echo "$s" | grep -q "PR #7, merged 2026-01-02. 9.9.9 (Fake Code). 1 run(s) per arm."' "$s"
check "names the skills loaded and their digest" 'echo "$s" | grep -q "^\`skills\` loaded 2 skill(s) from $home/.claude/skills, digest [0-9a-f]\{12\}: gadget, widget.$"' "$s"

echo "skills set"
first=$(python3 -c "import json; print(json.load(open('$d/run.json'))['skills']['digest'])")
echo 'widget v2' > "$home/.claude/skills/widget/SKILL.md"
python3 "$REPLAY" run "$task" "$WORK/e" --model m --runs 1 --arms skills >/dev/null 2>&1
d2="$WORK/e/app-pr7/$(date +%F)-m"
check "an edited skill changes the digest" '[ "$(python3 -c "import json; print(json.load(open(\"$d2/run.json\"))[\"skills\"][\"digest\"])")" != "$first" ]' "same digest"
check "--arms skills runs that arm alone" '[ -f "$d2/skills/run-1/meta.json" ] && [ ! -e "$d2/plain" ]' "$(ls "$d2")"
alt="$WORK/alt-skills"
mkdir -p "$alt/only"
echo 'only' > "$alt/only/SKILL.md"
rm -rf "$log"/*
python3 "$REPLAY" run "$task" "$WORK/f" --model m --runs 1 --arms skills --skills-dir "$alt" >/dev/null 2>&1
check "--skills-dir loads that set instead" '[ "$(cat "$(dirname "$(ls "$log"/*/argv | head -1)")/skills")" = only ]' "$(cat "$log"/*/skills)"
mkdir -p "$WORK/empty"
out=$(python3 "$REPLAY" run "$task" "$WORK/g" --model m --runs 1 --skills-dir "$WORK/empty" 2>&1); code=$?
check "no skills to load is refused before running" '[ "$code" -ne 0 ] && echo "$out" | grep -q "holds no skills" && [ ! -e "$WORK/g/app-pr7/$(date +%F)-m" ]' "$out"
out=$(python3 "$REPLAY" run "$task" "$WORK/h" --model m --runs 1 --arms plain,skill 2>&1); code=$?
check "an unknown arm is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "unknown arm(s): skill"' "$out"
check "a dry run needs no skills" 'python3 "$REPLAY" run "$task" "$WORK/l" --model none --runs 0 --skills-dir "$WORK/empty" >/dev/null 2>&1' "refused"
check "plain alone needs no skills" 'python3 "$REPLAY" run "$task" "$WORK/k" --model m --runs 1 --arms plain --skills-dir "$WORK/empty" >/dev/null 2>&1' "refused"

echo "task file outside the repo"
outside="$WORK/skills-clone/replays/app/app-pr7"
mkdir -p "$outside"
git -C "$WORK/skills-clone" init -q -b main
printf 'repo: someone/app\n' | cat - "$task" > "$outside/task.yaml"
out=$(python3 "$REPLAY" run "$outside/task.yaml" "$WORK/o1" --model none --runs 0 2>&1); code=$?
check "without --repo it says to pass one" '[ "$code" -ne 0 ] && echo "$out" | grep -q "neither the task.s base nor its head: the task file isn.t in the PR.s repo. Pass --repo <a clone of someone/app>"' "$out"
rm -rf "$WORK/skills-clone/.git"
out=$(python3 "$REPLAY" run "$outside/task.yaml" "$WORK/o2" --model none --runs 0 2>&1); code=$?
check "outside any repo it says to pass one" '[ "$code" -ne 0 ] && echo "$out" | grep -q "isn.t in a git repo: pass --repo <a clone of someone/app>"' "$out"
python3 "$REPLAY" run "$outside/task.yaml" "$WORK/o3" --repo "$repo" --model none --runs 0 >/dev/null 2>&1
s=$(python3 "$REPLAY" summarize "$WORK/o3/app-pr7/"* 2>&1)
check "with --repo it replays that repo" 'echo "$s" | grep -qF "| original PR | 1/1 | 1/1 |"' "$s"
rm -rf "$log"/*
python3 "$REPLAY" run "$outside/task.yaml" "$WORK/o4" --repo "$repo" --model m --runs 1 --arms plain >/dev/null 2>&1
check "a task file outside the repo strips none of the repo's own files" 'grep -qx add.sh "$(dirname "$(ls "$log"/*/argv | head -1)")/files" && grep -qx replays "$(dirname "$(ls "$log"/*/argv | head -1)")/files"' "$(cat "$log"/*/files)"

echo "bad tasks"
sed '/^test_command/d' "$task" > "$repo/replays/app/app-pr7/no-test.yaml"
check "a task without test_command is refused" '! python3 "$REPLAY" run "$repo/replays/app/app-pr7/no-test.yaml" "$WORK/x" --model m --runs 0 >/dev/null 2>&1' "accepted"
sed "s/^head: .*/head: 0123456789abcdef0123456789abcdef01234567/" "$task" > "$repo/replays/app/app-pr7/no-head.yaml"
out=$(python3 "$REPLAY" run "$repo/replays/app/app-pr7/no-head.yaml" "$WORK/x" --model m --runs 0 2>&1); code=$?
check "a head that isn't fetched is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "no commit .* (head). Fetch it first"' "$out"
sed -e "s/^head: .*/head: $base/" -e 's/^test_command: .*/test_command: "true"/' \
  "$task" > "$repo/replays/app/app-pr7/no-op.yaml"
python3 "$REPLAY" run "$repo/replays/app/app-pr7/no-op.yaml" "$WORK/y" --model m --runs 0 >/dev/null 2>&1
s=$(python3 "$REPLAY" summarize "$WORK/y/app-pr7/"*)
check "warns when the hidden tests pass on the base" 'echo "$s" | grep -q "already pass on the base"' "$s"
check "the base row says they pass there" 'echo "$s" | grep -qF "| base | 1/1 | 1/1 | – |"' "$s"

echo "draft task"
draft="$repo/replays/app/app-pr7/draft.yaml"
sed -e 's/^prompt: |$/prompt: TODO/' -e '/^  \/widget fix add$/d' "$task" > "$draft"
check "the draft's prompt is TODO" 'grep -qx "prompt: TODO" "$draft" && ! grep -q "/widget" "$draft"' "$(cat "$draft")"
rm -rf "$log"/*
out=$(python3 "$REPLAY" run "$draft" "$WORK/t1" --model m --runs 1 2>&1); code=$?
check "a model run with the prompt still TODO is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "\`prompt\` is still TODO" && [ ! -e "$WORK/t1/app-pr7" ] && [ -z "$(ls -A "$log")" ]' "$out"
sed -e 's/^plain_prompt: |$/plain_prompt: todo/' -e '/^  Fix add.sh so it adds.$/d' "$task" > "$repo/replays/app/app-pr7/draft2.yaml"
out=$(python3 "$REPLAY" run "$repo/replays/app/app-pr7/draft2.yaml" "$WORK/t2" --model m --runs 1 --arms plain 2>&1); code=$?
check "and with plain_prompt still TODO" '[ "$code" -ne 0 ] && echo "$out" | grep -q "\`plain_prompt\` is still TODO"' "$out"
check "the dry check runs on a draft" 'python3 "$REPLAY" run "$draft" "$WORK/t3" --model none --runs 0 >/dev/null 2>&1' "refused"

echo "plan"
plan() { python3 "$REPLAY" plan "$@" 2>&1; }
other_task="$repo/replays/app/app-pr8/task.yaml"
third_task="$repo/replays/app/app-pr9/task.yaml"
mkdir -p "$(dirname "$other_task")" "$(dirname "$third_task")"
sed 's/^id: .*/id: app-pr8/' "$task" > "$other_task"
sed 's/^id: .*/id: app-pr9/' "$task" > "$third_task"
check "1 PR, 1 model, 2 arms, 2 runs" '[ "$(plan "$task" --model m --runs 2)" = "plan: 1 PR x 1 model x 2 arms x 2 runs = 4 model runs; 9 grader calls" ]' "$(plan "$task" --model m --runs 2)"
check "1 PR, 1 model, 1 arm, 1 run" '[ "$(plan "$task" --model m --runs 1 --arms plain)" = "plan: 1 PR x 1 model x 1 arm x 1 run = 1 model run; 3 grader calls" ]' "$(plan "$task" --model m --runs 1 --arms plain)"
check "the default is 3 runs" '[ "$(plan "$task" --model m)" = "plan: 1 PR x 1 model x 2 arms x 3 runs = 6 model runs; 13 grader calls" ]' "$(plan "$task" --model m)"
check "2 PRs, 2 models, 2 arms, 3 runs" '[ "$(plan "$task" "$other_task" --model a b --runs 3)" = "plan: 2 PRs x 2 models x 2 arms x 3 runs = 24 model runs; 52 grader calls" ]' "$(plan "$task" "$other_task" --model a b --runs 3)"
check "3 PRs, 1 model, 1 arm, 2 runs" '[ "$(plan "$task" "$other_task" "$third_task" --model a --runs 2 --arms skills)" = "plan: 3 PRs x 1 model x 1 arm x 2 runs = 6 model runs; 15 grader calls" ]' "$(plan "$task" "$other_task" "$third_task" --model a --runs 2 --arms skills)"
check "a model named twice counts once" '[ "$(plan "$task" --model a a --runs 1)" = "plan: 1 PR x 1 model x 2 arms x 1 run = 2 model runs; 5 grader calls" ]' "$(plan "$task" --model a a --runs 1)"
check "a draft with the prompt TODO still counts" '[ "$(plan "$draft" --model m --runs 2)" = "plan: 1 PR x 1 model x 2 arms x 2 runs = 4 model runs; 9 grader calls" ]' "$(plan "$draft" --model m --runs 2)"
rm -rf "$log"/*
plan "$task" --model m --runs 2 >/dev/null
check "plan starts no model and writes nothing" '[ -z "$(ls -A "$log")" ] && [ -z "$(git -C "$repo" status --porcelain --ignored -- . ":!replays")" ]' "$(ls "$log"; git -C "$repo" status --porcelain)"
out=$(plan "$task" "$task" --model m --runs 1); code=$?
check "the same PR twice is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "are both app-pr7"' "$out"
out=$(plan "$task" --model m --runs 0); code=$?
check "--runs 0 is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "nothing to count"' "$out"
out=$(plan "$task" --model m --runs 1 --arms plain,skill); code=$?
check "an unknown arm is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "unknown arm(s): skill"' "$out"
out=$(plan "$WORK/no-such.yaml" --model m); code=$?
check "a missing task file is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "can.t read it"' "$out"
printf 'pr: 1\n' > "$WORK/no-id.yaml"
out=$(plan "$WORK/no-id.yaml" --model m); code=$?
check "a task file without an id is refused" '[ "$code" -ne 0 ] && echo "$out" | grep -q "\`id\` is required"' "$out"
out=$(plan "$task" --runs 1); code=$?
check "--model is required" '[ "$code" -ne 0 ]' "$out"

req="$(dirname "$REPLAY")/../requirements.txt"
check "requirements.txt is skills-audit's, so the two pins can't drift" 'cmp -s "$req" "$(dirname "$REPLAY")/../../skills-audit/requirements.txt"' "$(diff "$req" "$(dirname "$REPLAY")/../../skills-audit/requirements.txt" 2>&1 | head -3)"
no_yaml="$WORK/no-yaml"
mkdir -p "$no_yaml/yaml" && echo 'raise ImportError("no yaml here")' > "$no_yaml/yaml/__init__.py"
out=$(PYTHONPATH="$no_yaml" python3 "$REPLAY" doctor 2>&1); code=$?
named="$(printf '%s' "$out" | sed -n 's/.*--require-hashes -r //p')"
check "without PyYAML: exit 2, naming the hash-pinned install and a file that exists" '[ "$code" -eq 2 ] && [ -f "$named" ] && cmp -s "$named" "$req"' "exit $code: $out"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
