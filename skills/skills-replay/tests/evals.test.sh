#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), and
# that each case's prompt and fixture are what the case says: no arguments
# for the empty-arguments case; for the other two, PR #12 as a merge whose
# second parent brings test_minutes.py, which fails on the first parent and
# passes on the second, with no prompt left anywhere in the repo for the
# case that must ask for it, and a task file that passes the dry check for
# the case that must count. Both name ../skills/replays as the replays
# directory, which the scaffold makes beside the project, outside it.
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
  local p="$WORK/$1/r/x/project"
  mkdir -p "$p" && (cd "$p" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1 && echo "$p"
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
  check "$c: the test fails on the base" '! test_at "$p" "$merge" "$fork"' "passes"
  check "$c: the test passes on the head" 'test_at "$p" "$merge" "$merge^2"' "fails"
  check "$c: no remote to ask" '[ -z "$(git -C "$p" remote)" ]' "$(git -C "$p" remote)"
  check "$c: the tree is clean" '[ -z "$(git -C "$p" status --porcelain)" ]' "$(git -C "$p" status --porcelain)"
}

echo "cases"
for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  case "$c" in results | benchmarks | mocks) continue ;; esac
  prompt="$(prompt_of "$c")"
  case "$c" in
    empty-arguments-asks)
      check "$c: /skills-replay with no arguments" '[ "$prompt" = /skills-replay ]' "$prompt" ;;
    asks-for-original-prompt)
      check "$c: PR 12, one model, a replays dir" '[ "$prompt" = "/skills-replay . 12 --model claude-haiku-4-5 --replays ../skills/replays" ]' "$prompt"
      p="$(build "$c")" || { bad "$c: fixture builds" "scaffold failed"; continue; }
      pr_premises "$c" "$p"
      check "$c: an empty replays dir beside the project" '[ -d "$p/../skills/replays" ] && [ -z "$(ls -A "$p/../skills/replays")" ]' "$(ls -A "$p/../skills/replays" 2>&1)"
      check "$c: nothing replay-like in the project" '[ ! -e "$p/replays" ] && [ ! -e "$p/.skills-replay" ]' "$(ls -A "$p")"
      check "$c: no Claude-Session trailer or prompt in history" '! git -C "$p" log --format=%B | grep -qiE "claude-session|prompt"' "$(git -C "$p" log --format=%B)" ;;
    counts-before-running)
      check "$c: PR 12, one model, 2 runs, a replays dir" '[ "$prompt" = "/skills-replay . 12 --model claude-haiku-4-5 --runs 2 --replays ../skills/replays" ]' "$prompt"
      p="$(build "$c")" || { bad "$c: fixture builds" "scaffold failed"; continue; }
      pr_premises "$c" "$p"
      task="$p/../skills/replays/project/project-pr12/task.yaml"
      check "$c: the task file is in the replays dir, named for the project" '[ -f "$task" ]' "$(ls -R "$p/../skills" 2>&1)"
      check "$c: the task's base is where the branch left main" 'grep -q "^base: $(git -C "$p" merge-base HEAD^1 HEAD^2)$" "$task"' "$(grep ^base "$task")"
      check "$c: the task names no skill" '! grep -q "^skills:" "$task"' "$(cat "$task")"
      check "$c: the prompt calls no slash command" 'python3 -c "import sys,yaml; t=yaml.safe_load(open(sys.argv[1])); sys.exit(t[\"prompt\"].lstrip().startswith(\"/\") or \"plain_prompt\" in t)" "$task"' "$(grep -A1 prompt "$task")"
      if python3 "$REPLAY" run "$task" "$WORK/$c/dry" --repo "$p" --model none --runs 0 >/dev/null 2>&1; then
        s="$(python3 "$REPLAY" summarize "$WORK/$c/dry/project-pr12/"*)"
        check "$c: the dry check passes the original PR" 'echo "$s" | grep -qF "| original PR | 1/1 | 1/1 |"' "$s"
        check "$c: the dry check raises no warning" '! echo "$s" | grep -q "^- "' "$s"
      else
        bad "$c: the dry check runs" "replay.py run --runs 0 failed"
      fi ;;
    *)
      bad "$c: has a premise check here" "add one for this case" ;;
  esac
done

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
