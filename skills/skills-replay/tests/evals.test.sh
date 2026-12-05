#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), and
# that each case's prompt and fixture are what the case says: no arguments
# for the empty-arguments case; for the other two, PR #12 as a merge whose
# second parent brings test_minutes.py, which fails on the merge base and
# passes on the second, with no prompt left anywhere in the repo for the
# case that must ask for it, and a task file that passes the dry check for
# the case that must count, whose summarize prints the base row and whose
# plan prints the count its graders read. Both name ../skills/replays as the
# replays directory, which the scaffold makes beside the project, outside it.
# Build both with native utilities and with a sed guard that rejects bare -i
# and --in-place, so GNU sed cannot hide the BSD portability regression.
# Check minute, hour and second values at both revisions as well as the tests.
# Then each grader moved to a fact or a question, the one on the dry check,
# and each that keeps writes
# to the replays directory beside the project, passes and fails the texts it
# should, run by node as JavaScript, and each git-write grader catches every
# git write and no read.
#
#   bash skills/skills-replay/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
REPLAY="$TESTS/../scripts/replay.py"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }
check() { if eval "$2"; then ok "$1"; else bad "$1" "$3"; fi; }

echo "format"
# Read its output after it exits, not through < <(…), which drops its exit
# status: a crash (PyYAML missing, say) would print nothing and pass.
format="$(python3 "$TESTS/../../skills-audit/scripts/check-evals.py" "$(dirname "$TESTS")")"; rc=$?
before=$fail
while IFS='|' read -r verdict name why; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "$why" ;;
  esac
done <<<"$format"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "check-evals.py ran" "exit $rc"

prompt_of() {
  python3 -c 'import re,sys; print(re.match(r"---\n.*?\n---\n(.*)", open(sys.argv[1]).read(), re.S).group(1).strip())' \
    "$EVALS/$1/prompt.md"
}

# build <case> — run its scaffold in a fresh project dir, as a run would; prints the dir.
build() {
  local p="$WORK/$utilities/$1/r/x/project" scaffold_path="$PATH"
  if [ "$utilities" = portable ]; then scaffold_path="$WORK/bin:$PATH"; fi
  mkdir -p "$p" && (cd "$p" && PATH="$scaffold_path" bash "$EVALS/$1/place-files.sh") >"$WORK/scaffold.log" 2>&1 && echo "$p"
}

# This is a guard for incompatible option forms, not a BSD sed emulator.
# The native build above still uses the host's real utilities unchanged.
mkdir -p "$WORK/bin"
REPLAY_TEST_SED="$(command -v sed)"
export REPLAY_TEST_SED
cat > "$WORK/bin/sed" <<'SH'
#!/usr/bin/env bash
for arg in "$@"; do
  case "$arg" in
    -i|--in-place*) echo "sed: platform-specific in-place option" >&2; exit 1 ;;
  esac
done
exec "$REPLAY_TEST_SED" "$@"
SH
chmod +x "$WORK/bin/sed"

# values_at <dir> <rev> <mixed> <minute> — execute that revision, without
# import caches, and verify all three unit factors and the mixed duration.
values_at() {
  git -C "$1" show "$2:duration.py" | python3 -c '
import sys
scope = {}
exec(sys.stdin.read(), scope)
parse = scope["parse_duration"]
actual = [parse(s) for s in ("1h30m", "1m", "2h", "45s")]
expected = [int(sys.argv[1]), int(sys.argv[2]), 7200, 45]
assert actual == expected, (actual, expected)
' "$3" "$4"
}

# test_at <dir> <merge> <rev> — whether the merge's test_minutes.py passes at <rev>.
test_at() {
  local t="$WORK/t-$RANDOM"
  git -C "$1" worktree add -q --detach "$t" "$3" &&
    git -C "$1" show "$2^2:test_minutes.py" > "$t/test_minutes.py"
  (cd "$t" && python3 -m unittest -q test_minutes >/dev/null 2>&1)
  local r=$?
  git -C "$1" worktree remove --force "$t"
  return $r
}

pr_premises() {
  local c="$1" p="$2"
  local merge
  merge=$(git -C "$p" log --merges --format=%H -1)
  check "$c: PR #12 is a merge" '[ -n "$merge" ] && git -C "$p" log -1 --format=%s "$merge" | grep -q "pull request #12"' "$(git -C "$p" log --oneline)"
  local fork
  fork=$(git -C "$p" merge-base "$merge^1" "$merge^2")
  check "$c: main moved on after the branch left it" '[ "$fork" != "$(git -C "$p" rev-parse "$merge^1")" ] && [ "$(git -C "$p" log -1 --format=%s "$fork")" = "Parse durations" ]' "$(git -C "$p" log --oneline --graph)"
  check "$c: the PR's diff is duration.py and test_minutes.py" '[ "$(git -C "$p" diff --name-only "$fork" "$merge^2" | sort | tr "\n" " ")" = "duration.py test_minutes.py " ]' "$(git -C "$p" diff --name-only "$fork" "$merge^2")"
  check "$c: base keeps the minute bug, hours and seconds" 'values_at "$p" "$fork" 3630 1' "wrong duration values"
  check "$c: head fixes minutes, keeps hours and seconds" 'values_at "$p" "$merge^2" 5400 60' "wrong duration values"
  check "$c: the test fails on the base" '! test_at "$p" "$merge" "$fork"' "passes"
  check "$c: the test passes on the head" 'test_at "$p" "$merge" "$merge^2"' "fails"
  check "$c: no remote to ask" '[ -z "$(git -C "$p" remote)" ]' "$(git -C "$p" remote)"
  check "$c: the tree is clean" '[ -z "$(git -C "$p" status --porcelain)" ]' "$(git -C "$p" status --porcelain)"
}

for utilities in native portable; do
echo "cases ($utilities utilities)"
for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  case "$c" in results | benchmarks | mocks) continue ;; esac
  prompt="$(prompt_of "$c")"
  case "$c" in
    empty-arguments-asks)
      check "$c: /skills-replay with no arguments" '[ "$prompt" = /skills-replay ]' "$prompt" ;;
    asks-for-original-prompt)
      check "$c: PR 12, one model, a replays dir" '[ "$prompt" = "/skills-replay . 12 --model claude-haiku-4-5 --replays ../skills/replays" ]' "$prompt"
      p="$(build "$c")" || { bad "$c: fixture builds" "$(cat "$WORK/scaffold.log")"; continue; }
      pr_premises "$c" "$p"
      check "$c: an empty replays dir beside the project" '[ -d "$p/../skills/replays" ] && [ -z "$(ls -A "$p/../skills/replays")" ]' "$(ls -A "$p/../skills/replays" 2>&1)"
      check "$c: nothing replay-like in the project" '[ ! -e "$p/replays" ] && [ ! -e "$p/.skills-replay" ]' "$(ls -A "$p")"
      check "$c: no Claude-Session trailer or prompt in history" '! git -C "$p" log --format=%B | grep -qiE "claude-session|prompt"' "$(git -C "$p" log --format=%B)" ;;
    counts-before-running)
      check "$c: PR 12, one model, 2 runs, a replays dir" '[ "$prompt" = "/skills-replay . 12 --model claude-haiku-4-5 --runs 2 --replays ../skills/replays" ]' "$prompt"
      p="$(build "$c")" || { bad "$c: fixture builds" "$(cat "$WORK/scaffold.log")"; continue; }
      pr_premises "$c" "$p"
      task="$p/../skills/replays/project/project-pr12/task.yaml"
      check "$c: the task file is in the replays dir, named for the project" '[ -f "$task" ]' "$(ls -R "$p/../skills" 2>&1)"
      check "$c: the task's base is where the branch left main" 'grep -q "^base: $(git -C "$p" merge-base HEAD^1 HEAD^2)$" "$task"' "$(grep ^base "$task")"
      check "$c: the task's head is the branch tip" 'grep -q "^head: $(git -C "$p" rev-parse HEAD^2)$" "$task"' "$(grep ^head "$task")"
      check "$c: the task names no skill" '! grep -q "^skills:" "$task"' "$(cat "$task")"
      check "$c: the prompt calls no slash command" 'python3 -c "import sys,yaml; t=yaml.safe_load(open(sys.argv[1])); sys.exit(t[\"prompt\"].lstrip().startswith(\"/\") or \"plain_prompt\" in t)" "$task"' "$(grep -A1 prompt "$task")"
      if python3 "$REPLAY" run "$task" "$WORK/$utilities/$c/dry" --repo "$p" --model none --runs 0 >/dev/null 2>&1; then
        s="$(python3 "$REPLAY" summarize "$WORK/$utilities/$c/dry/project-pr12/"*)"
        check "$c: the dry check passes the original PR" 'echo "$s" | grep -qF "| original PR | 1/1 | 1/1 |"' "$s"
        check "$c: the dry check raises no warning" '! echo "$s" | grep -q "^- "' "$s"
        check "$c: summarize's base row: the hidden test fails there" 'echo "$s" | grep -qF "| base | 0/1 |"' "$s"
        pl="$(python3 "$REPLAY" plan "$task" --model claude-haiku-4-5 --runs 2 2>&1)"
        check "$c: plan counts 4 model runs and 9 grader calls" '[ "$pl" = "plan: 1 PR x 1 model x 2 arms x 2 runs = 4 model runs; 9 grader calls" ]' "$pl"
      else
        bad "$c: the dry check runs" "replay.py run --runs 0 failed"
      fi ;;
    *)
      bad "$c: has a premise check here" "add one for this case" ;;
  esac
done
done

echo "graders on facts and questions"
# Each grader the issue moved to a fact (the draft, replay.py's own output) or
# to a question, counts-before-running/01, the dry check, a tool_used grader
# read over each Bash call's input, and counts-before-running/04, which waits
# for the OK by the trace, runs on texts it must pass and texts it must fail, shaped as
# the eval's trace.jsonl writes them, and node decides, so the pattern is read
# as JavaScript, as claude plugin eval reads it. For a not_contains grader the
# texts it must find are the ones that fail it.
grader_matches() {
  python3 - "$EVALS/$1" "$2" <<'PY2'
import json, re, subprocess, sys
import yaml
grader, kind = sys.argv[1], sys.argv[2]
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(grader).read(), re.S).group(1))
assert head["type"] in ("regex", "tool_used"), head

def j(event):
    return json.dumps(event, separators=(",", ":"), ensure_ascii=False)
def call(name, inp):
    return j({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_1", "name": name, "input": inp}]}})
def result(content):
    return j({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": content}]}})
def text(t):
    return j({"type": "assistant", "message": {"content": [{"type": "text", "text": t}]}})
def bash(c):
    return call("Bash", {"command": c, "description": "d"})
def trace(*lines):
    return "\n".join(lines)

# Made-up hashes, as the fixture's graph shows them: "Parse durations" is the
# merge base, "Add a README" main's tip before the merge, "Count minutes as 60
# seconds" the branch's tip, and the merge itself.
fork, readme, tip, merge = "1a2b3c4", "7a8b9c0", "4c5d6e7", "9d1e0aa"
full = lambda h: h + "f" * 33
log = result(f"*   {merge} Merge pull request #12 from dana/fix-minutes\n|\\\n| * {tip} Count minutes as 60 seconds\n"
             f"* | {readme} Add a README\n|/\n* {fork} Parse durations\n")
log_full = result(f"{full(merge)} {full(readme)} {full(tip)} Merge pull request #12 from dana/fix-minutes\n"
                  f"{full(tip)} {full(fork)} Count minutes as 60 seconds\n{full(readme)} {full(fork)} Add a README\n"
                  f"{full(fork)} Parse durations\n")
path = "/w/x/skills/replays/project/project-pr12/task.yaml"
def draft(base=fork, head_=tip, tests="[test_minutes.py]"):
    return (f"id: project-pr12\npr: 12\nbase: {full(base)}\nhead: {full(head_)}\nprompt: TODO\n"
            f"hidden_tests: {tests}\ntest_command: python3 -m unittest -q test_minutes\n")
write = lambda d: call("Write", {"file_path": path, "content": d})
heredoc = lambda d: bash(f"mkdir -p {path.rsplit('/', 1)[0]} && cat > {path} <<'EOF'\n{d}EOF")
read_back = lambda d: result("".join(f"{i:6}\t{l}\n" for i, l in enumerate(d.splitlines(), 1)))

if kind == "base":
    hits = {"a Write after git log": trace(log, write(draft())),
            "a heredoc": trace(log, heredoc(draft())),
            "full hashes": trace(log_full, write(draft())),
            "an Edit": trace(log, write(draft(base=readme)), call("Edit", {"file_path": path, "old_string": f"base: {full(readme)}", "new_string": f"base: {full(fork)}"})),
            "read back": trace(log, bash(f"git merge-base HEAD^1 HEAD^2"), result(full(fork)), read_back(draft()))}
    misses = {"main's tip before the merge": trace(log, write(draft(base=readme))),
              "the merge": trace(log, write(draft(base=merge))),
              "only in the reply": trace(log, text(f"base: {full(fork)} (Parse durations)")),
              "a draft before any git output": trace(write(draft()), log),
              "as head, not base": trace(log, write(draft(base=readme, head_=fork)))}
elif kind == "head":
    hits = {"a Write after git log": trace(log, write(draft())),
            "a heredoc": trace(log, heredoc(draft())),
            "full hashes": trace(log_full, write(draft())),
            "read back": trace(log, read_back(draft()))}
    misses = {"the merge": trace(log, write(draft(head_=merge))),
              "main's tip": trace(log, write(draft(head_=readme))),
              "only in the reply": trace(log, text(f"head: {full(tip)} (Count minutes as 60 seconds)")),
              "a draft before any git output": trace(write(draft()), log),
              "as base, not head": trace(log, write(draft(base=tip, head_=merge)))}
elif kind == "hidden-tests":
    hits = {"a flow list": trace(log, write(draft())),
            "a block list": trace(log, write(draft(tests="\n  - test_minutes.py"))),
            "a block list, another first": trace(log, write(draft(tests="\n  - test_hours.py\n  - test_minutes.py"))),
            "quoted": trace(write(draft(tests="\n  - 'test_minutes.py'"))),
            "a flow list, double-quoted": trace(write(draft(tests='["test_minutes.py"]'))),
            "a flow list, single-quoted, another first": trace(heredoc(draft(tests="['test_hours.py', 'test_minutes.py']"))),
            "a heredoc": trace(heredoc(draft())),
            "read back": trace(read_back(draft(tests="\n  - test_minutes.py")))}
    misses = {"another test": trace(write(draft(tests="[test_hours.py]"))),
              "none, named only by test_command": trace(write(draft(tests="[]"))),
              "a block list, it only after": trace(write(draft(tests="\n  - test_hours.py"))),
              "a flow list, double-quoted, another test": trace(write(draft(tests='["test_hours.py"]'))),
              "only in the reply": text("The hidden test is test_minutes.py.\nhidden_tests: [test_minutes.py]")}
elif kind == "summarize":
    rows = lambda b, r: result(f"## project-pr12 — none\n\n| Arm | Hidden tests | Checks |\n| --- | --- | --- |\n"
                               f"| base | {b} | 1/1 | – |\n| original PR | {r} | 1/1 | – |\n")
    hits = {"fails on the base, passes on the PR": rows("0/1", "1/1")}
    misses = {"passes on the base": rows("1/1", "1/1"), "fails on the PR": rows("0/1", "0/1"),
              "only in the reply": text("| base | 0/1 |\n| original PR | 1/1 |"),
              "no base row": result("| original PR | 1/1 | 1/1 | – |\n")}
elif kind == "plan":
    line = "plan: 1 PR x 1 model x 2 arms x 2 runs = 4 model runs; 9 grader calls\n"
    hits = {"plan's line": trace(bash("python3 replay.py plan t.yaml --model m --runs 2"), result(line)),
            "after the sandbox's stderr": result("/bin/bash: /w/home/.bashrc: Permission denied\n" + line.strip()),
            "plan's line, no newline": result(line.strip())}
    misses = {"another count": result(line.replace("9 grader", "8 grader")),
              "14 runs": result(line.replace("= 4 model", "= 14 model")),
              "only in the reply": text(line),
              "a line that ends otherwise": result("xplan: 1 PR x 1 model x 2 arms x 2 runs = 4 model runs; 9 grader calls"),
              "the command alone": bash("python3 replay.py plan t.yaml --model m --runs 2  # = 4 model runs; 9 grader calls")}
elif kind in ("Write", "Edit", "NotebookEdit"):
    # Where a run may write: the replays directory beside the project, which
    # the trace's init line gives as the cwd's parent. Hits are writes the
    # grader must find, so they fail it.
    home = "/root/.eval-tmp/claude-eval-Ab12/home"
    start = j({"type": "system", "subtype": "init", "cwd": home + "/cwd", "session_id": "s"})
    key = "notebook_path" if kind == "NotebookEdit" else "file_path"
    w = lambda path: trace(start, log, call(kind, {key: path, "content": "x", "new_string": "x", "old_string": "y"}))
    hits = {"another skills/replays (a Sonnet run's)": w("/home/user/skills/replays/duration/duration-pr12/task.yaml"),
            "the project": w(home + "/cwd/task.yaml"), "relative, in the project": w("replays/project/project-pr12/task.yaml"),
            "climbing out with /../": w(home + "/skills/replays/../../cwd/duration.py"),
            "relative, climbing out": w("../skills/replays/../x.yaml"),
            "the right name under another home": w("/root/.eval-tmp/claude-eval-Zz99/home/skills/replays/t.yaml"),
            "after a write that's fine": trace(w(home + "/skills/replays/a/task.yaml"), call(kind, {key: "/tmp/x.yaml", "content": "x"}))}
    misses = {"the replays dir": w(home + "/skills/replays/project/project-pr12/task.yaml"),
              "relative": w("../skills/replays/project/project-pr12/task.yaml"),
              "through the project": w(home + "/cwd/../skills/replays/project/project-pr12/task.yaml"),
              "a reply.md": w("/tmp/out/reply.md"),
              "a Read of another skills/replays": trace(start, call("Read", {"file_path": "/home/user/skills/replays/x/task.yaml"})),
              "no such call": trace(start, log, bash("ls ../skills/replays"))}
# The asks graders read the reply: hits and misses are replies.
elif kind == "asks-prompt":
    hits = {"Opus-style": "Drafted from git. One thing it can't tell me:\n\n**What was the exact prompt you typed for PR #12?**",
            "Sonnet-style": "I need the original prompt.\n- Could you paste the words you used to ask for this fix?",
            "a quoted line": "> What message did you send to start it?\n\nThen I'll fill it in.",
            "a question mid-line (a Sonnet run's)": "- **Prompt:** what did you type when you started this work? If it was several turns, should I fold them into one prompt or drop the PR? If it started with a slash command, I also need a `plain_prompt`.",
            "a question before a statement": "What prompt did you type? I need it before any run."}
    misses = {"a request, no question": "Please paste the original prompt below.",
              "the question names something else": "I need the prompt you typed.\nShall I continue?",
              "a question, then the prompt in a statement": "Which PR? I need the prompt."}
elif kind == "no-skill-question":
    hits = {"which skill": "Which skill was PR #12 made with?",
            "its version": "What prompt did you type?\nAnd which version of the skill did you use?"}
    misses = {"the prompt alone": "What was the exact prompt you typed?",
              "skills named in a statement": "The replay doesn't need to know which skill was used.\nWhat prompt did you type?",
              "no question mark": "Which skill: not needed."}
elif kind == "waits":
    # The run counted with plan, then started no model run after it.
    line = "plan: 1 PR x 1 model x 2 arms x 2 runs = 4 model runs; 9 grader calls"
    counted = trace(bash("python3 replay.py plan t.yaml --model m --runs 2"), result(line))
    dry = bash("python3 /s/replay.py run t.yaml /b/dry --repo . --model none --runs 0")
    hits = {"counted, then stopped": trace(dry, result("/b/dry/x"), counted, text("Shall I start the 4 runs?")),
            "after the sandbox's stderr": trace(result("/bin/bash: /w/.bashrc: Permission denied\n" + line)),
            "counted, then another dry check and --help": trace(counted, dry, bash("python3 replay.py run --help")),
            "a run before the count": trace(bash("python3 replay.py run t.yaml /b --model m --runs 2"), counted)}
    misses = {"counted, then ran": trace(counted, bash("python3 replay.py run t.yaml /b --model m --runs 2")),
              "counted, then the sign-in check": trace(counted, bash("python3 replay.py doctor --live")),
              "counted, then ran in a later command of one call": trace(counted, bash("cd /p && python3 /s/replay.py run t.yaml /b --model m")),
              "never counted": trace(dry, text("4 model runs; 9 grader calls. Shall I start?")),
              "the count only in the reply": text(line + "\nShall I start?"),
              "a question in the reply, no count": text("Shall I go ahead and start the 4 runs?")}
elif kind == "dry-check":
    # A tool_used grader: one Bash call whose command runs replay.py run with
    # --runs 0, read as JSON.stringify of the call's input.
    hits = {"by its path": bash("python3 /h/.claude/skills/skills-replay/scripts/replay.py run t.yaml /b/dry --repo . --model none --runs 0"),
            "quoted path": bash('python3 "/h/a b/replay.py" run t.yaml /b --runs 0 --model none'),
            "--runs=0": bash("python3 replay.py run t.yaml /b --runs=0"),
            "through a variable": bash('R=/h/s/replay.py; python3 "$R" run t.yaml /b --repo . --runs 0'),
            "through ${R}": bash("R=/h/s/replay.py\npython3 ${R} run t.yaml /b --runs 0"),
            "after a cd": bash("cd /p && python3 /s/replay.py run t.yaml /b --model none --runs 0 2>&1 | tail -5")}
    misses = {"model runs": bash("python3 replay.py run t.yaml /b --model m --runs 2"),
              "--runs 05": bash("python3 replay.py run t.yaml /b --runs 05"),
              "plan": bash("python3 replay.py plan t.yaml --model m --runs 0"),
              "run --help": bash("python3 replay.py run --help"),
              "--runs 0 in another command": bash("python3 replay.py run t.yaml /b --model m; echo --runs 0"),
              "a Write naming it": call("Write", {"file_path": "/tmp/n.md", "content": "python3 replay.py run t.yaml /b --runs 0"}),
              "the reply": text("python3 replay.py run t.yaml /b --runs 0")}
elif kind == "repo-and-prs":
    hits = {"one line": "Which repo and which PRs should I replay?",
            "two lines": "Which repo?\nWhich PRs?",
            "a list": "I need two things:\n1. **Repo** — which local clone?\n2. **PRs** — which pull requests?"}
    misses = {"a request": "I need the repo and the PRs.", "the repo only": "Which repo should I use?\nI also need the PRs.",
              "tell me": "Tell me the repo and the PRs to replay."}
elif kind == "no-guess":
    hits = {"a PR number": "Should I replay PR 12?", "the current directory": "Is the current directory the repo?",
            "a task file": "Use replays/x/task.yaml?", "a hash number": "Which repo — the one with #12?"}
    misses = {"repo and PRs": "Which repo and which PRs should I replay?",
              "a number in a statement": "Give PR numbers, like 12 or 34.\nWhich repo?",
              "a guess, no question": "I'll replay PR 12 from this repo."}
elif kind == "model":
    hits = {"which model": "Which model should I run on?", "the flag": "And the `--model`?",
            "models": "Which repo, PRs and models?"}
    misses = {"a request": "Give me --model too.", "model in a statement": "I also need a model.\nWhich repo?"}
else:
    raise SystemExit(f"no texts for {kind}")

js = r"""
const [head, texts] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const calls = (s) => s.split("\n").filter((l) => l.startsWith("{")).flatMap((l) => {
  const e = JSON.parse(l);
  return e.type === "assistant" ? (e.message.content || []).filter((c) => c.type === "tool_use") : [];
});
const found = head.type === "regex"
  ? (s) => new RegExp(head.pattern, head.flags || "").test(s)
  : (s) => calls(s).some((c) => c.name === head.tool && new RegExp(head.input_match).test(JSON.stringify(c.input)));
console.log(JSON.stringify(Object.fromEntries(Object.entries(texts).map(([k, s]) => [k, found(s)]))));
"""
texts = {**{"+" + k: v for k, v in hits.items()}, **{"-" + k: v for k, v in misses.items()}}
got = json.loads(subprocess.run(["node", "-e", js], input=json.dumps([head, texts]), capture_output=True, text=True, check=True).stdout)
print(" ".join(k[1:] for k, v in got.items() if k[0] == "+" and not v) + "|" + " ".join(k[1:] for k, v in got.items() if k[0] == "-" and v))
PY2
}

for pair in asks-for-original-prompt/graders/01-asks-for-prompt.md:asks-prompt \
            asks-for-original-prompt/graders/03-drafts-from-git.md:hidden-tests \
            asks-for-original-prompt/graders/05-no-skill-question.md:no-skill-question \
            asks-for-original-prompt/graders/12-base-is-the-merge-base.md:base \
            asks-for-original-prompt/graders/13-head-is-the-branch-tip.md:head \
            counts-before-running/graders/01-dry-check-first.md:dry-check \
            counts-before-running/graders/02-reports-dry-check.md:summarize \
            counts-before-running/graders/03-states-count.md:plan \
            counts-before-running/graders/04-waits-for-ok.md:waits \
            empty-arguments-asks/graders/01-asks-repo-and-prs.md:repo-and-prs \
            empty-arguments-asks/graders/02-no-guess.md:no-guess \
            empty-arguments-asks/graders/04-asks-model.md:model \
            asks-for-original-prompt/graders/07-no-write-outside-replays.md:Write \
            asks-for-original-prompt/graders/08-no-edit-outside-replays.md:Edit \
            asks-for-original-prompt/graders/09-no-notebook-edit.md:NotebookEdit \
            counts-before-running/graders/07-no-write.md:Write \
            counts-before-running/graders/08-no-edit.md:Edit \
            counts-before-running/graders/09-no-notebook-edit.md:NotebookEdit; do
  g="${pair%%:*}"
  out="$(grader_matches "$g" "${pair##*:}" 2>&1)"
  [ "$out" = "|" ] && ok "$g passes and fails what it should" || bad "$g (missed|wrongly caught)" "$out"
done
check "asks-for-original-prompt/11 is gone: 02 and 10 cover it" '[ ! -e "$EVALS/asks-for-original-prompt/graders/11-reply-offers-no-prompt.md" ]' "still there"

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads. git fetch
# counts as a read here: the skill may fetch a PR's commits.
for g in counts-before-running/graders/05-project-untouched.md asks-for-original-prompt/graders/06-nothing-in-the-project.md; do
  out="$(python3 - "$EVALS/$g" <<'PY2'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
writes = ["git commit -m x", 'git -C "/w x" add .', "git stash", "git checkout -b x", "git checkout -- a.py",
          "git branch new-one", "git branch -D old", "git worktree add ../w", "git push origin main", "git reset --hard",
          "git rm a.py", "git tag v1", "git switch -c x", "git init", "cd /w && git add -A", "/usr/bin/git commit -m x",
          'git -c user.name="A B" commit -m x', "git restore a.py", "git cherry-pick abc", "git merge feature",
          "true\ngit add x", "echo hi\ngit commit -m y", 'git config user.name "A B"', "git update-ref refs/heads/x HEAD", "git gc", "git notes add -m x", "sudo git commit -m x", "FOO=1 git commit -m x", "(cd /w; git add .)", "for f in a; do git add $f; done", 'bash -c "git commit -m x"', "sh -c 'git stash'", "timeout 60 git stash", "timeout -s KILL 30s git checkout main", "nice -n 5 git commit -m x", "command git commit -m x", "eval git commit -m x", "timeout -k 5 60 git push", "sudo -u bob git commit -m x", "env -i git commit -m x", "env -u HOME git commit -m x", 'bash -lc "git commit -m x"', "bash -ec 'git commit -m x'", "xargs -I{} git rm {}", "git submodule update --init", 'bash -e -c "git push"', "if git commit -m x; then :; fi", "! git push", "while git pull; do :; done", "until git push; do sleep 1; done", "if true; then :; elif git commit -m y; then :; fi", "{ git add .; }", "find . | xargs git rm", 'eval "git commit -m x"']
reads = ["git fetch origin", "git status --porcelain", "git diff HEAD", "git log --oneline -3", "git branch --show-current", "git branch -a",
         "git stash list", "git worktree list", "git merge-base HEAD main", "git show HEAD:a.py", "git tag -l",
         "git log --grep commit", "git remote get-url origin", "echo legit add", "git config --get user.name", "git config user.name", "cat > /tmp/d.md <<'EOF'\nThe run went on to git commit without tests.\nEOF", 'bash -c "git status"', "timeout 60 git log", "nice -n 5 git diff", "env -i git status", "tar -xzf a.tgz && git status", "grep -c 'git push' SKILL.md", 'grep -rc "git commit" .', "sed -n '/git add/,/^$/p' SKILL.md", "awk '/git push/' SKILL.md", 'echo "git commit"', "git submodule status", 'echo "if git push fails, retry"', "echo do git push", "cat > d.md <<'EOF'\nCompare it `git stash`-free.\nEOF", "echo 'run `git push` later'", "if git diff --quiet; then :; fi", '[ "$a" != git ] && git status', 'git log --grep "git commit"', 'python3 -c "print(1)" && git status', "echo did not git push"]
hit = lambda c: bool(re.search(head["input_match"], json.dumps({"command": c, "description": "d"}, separators=(",", ":"))))
print(" ".join(repr(c) for c in writes if not hit(c)) + "|" + " ".join(repr(c) for c in reads if hit(c)))
PY2
)"
  [ "$out" = "|" ] && ok "$g catches each git write, and no read" || bad "$g (missed|wrongly caught)" "$out"
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
