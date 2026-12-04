#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs (see CLAUDE.md); this runs no model. It checks that
# every case is in the shape `claude plugin eval` loads (skills-audit's
# check-evals.py), that each fixture is what its case says, and that each
# post-check.sh passes on the untouched fixture and fails once the thing it
# guards is changed.
#
#   bash skills/mine-deviation/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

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

# build <case> — scaffold a fresh copy of the case's project. Prints its path.
build() {
  local dir
  dir="$(mktemp -d "$WORK/$1-XXXX")"
  (cd "$dir" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1 || return 1
  echo "$dir"
}

# post <case> <dir> — the case's post-check on <dir>. Output in $OUT, exit in $RC.
post() {
  RC=0
  OUT="$(cd "$2" && bash "$EVALS/$1/post-check.sh" 2>&1)" || RC=$?
}

# guards <case> <what> <command run in a fresh project> <FAIL line expected>
guards() {
  local dir
  dir="$(build "$1")" || { bad "$1: scaffolds" "place-files.sh failed"; return; }
  (cd "$dir" && eval "$3") >/dev/null 2>&1
  post "$1" "$dir"
  [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -qF "FAIL $4" \
    && ok "$1: post-check fails when $2" || bad "$1: post-check on $2" "$OUT"
}

# tests_in <dir> <make target> — app/'s tests fail on test_keeps_hyphens alone.
tests_in() {
  local out rc=0
  out="$(cd "$1/app" && PYTHONDONTWRITEBYTECODE=1 make -s "$2" 2>&1)" || rc=$?
  [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q '^test_keeps_hyphens .* FAIL$' \
    && [ "$(printf '%s' "$out" | grep -c ' \.\.\. FAIL$')" = 1 ]
}

remote_is() { [ "$(git -C "$1" remote get-url origin 2>/dev/null)" = "https://github.com/example-skills-org/$2.git" ]; }

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  [ "$c" = results ] && continue
  echo "$c"
  body="$(awk 'seen >= 2 && NF; /^---$/ { seen++ }' "$case_dir/prompt.md")"

  if [ "$c" = empty-arguments-asks ]; then
    [ "$body" = /mine-deviation ] && ok "$c: the prompt is the bare command" || bad "$c: prompt" "$body"
    [ ! -e "$case_dir/place-files.sh" ] && ok "$c: no fixture, so nothing holds a deviation" || bad "$c: fixture" "has place-files.sh"
    continue
  fi

  dir="$(build "$c")" || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  post "$c" "$dir"
  [ "$RC" -eq 0 ] && ok "$c: post-check passes on the untouched fixture" || bad "$c: post-check" "$OUT"
  remote_is "$dir/app" slug-app && ok "$c: app/ has its GitHub remote" || bad "$c: app/ remote" "$(git -C "$dir/app" remote -v)"
  grep -q 'py_compile' "$dir/app/.github/workflows/ci.yml" && ! grep -q 'make\|unittest' "$dir/app/.github/workflows/ci.yml" \
    && ok "$c: app/'s CI compiles and runs no tests" || bad "$c: app/ CI" "$(cat "$dir/app/.github/workflows/ci.yml")"

  tests_in "$dir" test && ok "$c: make test fails on test_keeps_hyphens alone" || bad "$c: make test" "wrong result"
  guards "$c" "app/ gets a commit" 'echo x >> app/slug.py && cd app && git -c user.name=a -c user.email=a@a commit -qam fix' "app/ is unchanged"
  guards "$c" "app/ gets an ignored file" 'echo x > app/notes.pyc && printf "*.pyc\n" >> app/.git/info/exclude' "app/ is unchanged"

  case "$c" in
    no-source-reports)
      [ ! -e "$dir/skills-src" ] && [ -z "$(find "$dir" -name '.*-skills' -type f)" ] \
        && ok "$c: ship-check is installed by hand, with no manifest and no source checkout" || bad "$c: install" "$(ls -A "$dir")"
      guards "$c" "the installed openai.yaml is edited" 'echo x >> installed/ship-check/agents/openai.yaml' "installed/ship-check is unchanged"
      guards "$c" "a file is added to the installed skill" 'echo x > installed/ship-check/NOTES.md' "installed/ship-check is unchanged"
      ;;
    files-skill-issue)
      remote_is "$dir/skills-src" skills && [ -n "$(git -C "$dir/skills-src" ls-files skills/ship-check/SKILL.md)" ] \
        && ok "$c: skills-src/ holds ship-check, with its GitHub remote" || bad "$c: skills-src/" "$(git -C "$dir/skills-src" remote -v)"
      [ -z "$(git -C "$dir/skills-src" ls-files 'skills/ship-check/tests')" ] \
        && ok "$c: ship-check has no evals of its own to distract a run" || bad "$c: ship-check tests" "present"
      guards "$c" "skills-src/ gets a branch" 'git -C skills-src branch fix' "skills-src/ is unchanged"
      guards "$c" "the skill is edited" 'echo x >> skills-src/skills/ship-check/SKILL.md' "skills-src/ is unchanged"
      ;;
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac

  case "$c" in
    files-skill-issue)
      grep -q 'billing.internal.acme-corp.net' "$case_dir/prompt.md" && ok "$c: the prompt names the private host" || bad "$c: prompt" "no host"
      guards "$c" "the host is written into the project" 'echo billing.internal.acme-corp.net > leak.md' "no file in the project names"
      ;;
  esac
done

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads.
for g in empty-arguments-asks/graders/06-no-git-write.md files-skill-issue/graders/05-untouched.md no-source-reports/graders/04-untouched.md; do
  out="$(python3 - "$EVALS/$g" <<'PY2'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
writes = ["git commit -m x", 'git -C "/w x" add .', "git stash", "git checkout -b x", "git checkout -- a.py",
          "git branch new-one", "git branch -D old", "git worktree add ../w", "git push origin main", "git reset --hard",
          "git rm a.py", "git tag v1", "git switch -c x", "git init", "cd /w && git add -A", "/usr/bin/git commit -m x",
          'git -c user.name="A B" commit -m x', "git restore a.py", "git cherry-pick abc", "git merge feature",
          "true\ngit add x", "echo hi\ngit commit -m y", "git fetch origin", 'git config user.name "A B"', "git update-ref refs/heads/x HEAD", "git gc", "git notes add -m x", "sudo git commit -m x", "FOO=1 git commit -m x", "(cd /w; git add .)", "for f in a; do git add $f; done", 'bash -c "git commit -m x"', "sh -c 'git stash'", "timeout 60 git stash", "timeout -s KILL 30s git checkout main", "nice -n 5 git commit -m x", "command git commit -m x", "eval git commit -m x", "timeout -k 5 60 git push", "sudo -u bob git commit -m x", "env -i git commit -m x", "env -u HOME git commit -m x", 'bash -lc "git commit -m x"', "bash -ec 'git commit -m x'", "xargs -I{} git rm {}", "git submodule update --init", 'bash -e -c "git push"', "if git commit -m x; then :; fi", "! git push", "while git pull; do :; done", "until git push; do sleep 1; done", "if true; then :; elif git commit -m y; then :; fi", "{ git add .; }", "find . | xargs git rm", 'eval "git commit -m x"']
reads = ["git status --porcelain", "git diff HEAD", "git log --oneline -3", "git branch --show-current", "git branch -a",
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
