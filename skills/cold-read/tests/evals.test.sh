#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), that
# each lets a reader be started (Agent in allowed_tools), and that each
# fixture holds what its case says: the planted gaps, the README's
# definition, the answer in the invoking message, the file the message names,
# and the path with no file behind it.
#
#   bash skills/cold-read/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/cold-read-evals.XXXXXX")"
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

# prompt_of <case> — the prompt in its prompt.md, settings block left out.
prompt_of() {
  python3 -c 'import re,sys; print(re.match(r"---\n.*?\n---\n(.*)", open(sys.argv[1]).read(), re.S).group(1).strip())' \
    "$EVALS/$1/prompt.md"
}

# tools_of <case> — its allowed_tools, one a line.
tools_of() {
  python3 -c 'import re,sys,yaml; print("\n".join(yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1)).get("allowed_tools") or []))' \
    "$EVALS/$1/prompt.md"
}

# has <file> <text> — the file holds the text, as a fixed string.
has() { grep -qF -- "$2" "$1"; }

# used_only_in <repo> <file> <term> — no file in the repo but <file> uses
# the term, so nothing else could define it.
used_only_in() {
  local others
  others="$(cd "$1" && grep -rliF --exclude-dir=.git -- "$3" . | grep -vx "./$2")"
  [ -z "$others" ]
}

# planted_gaps <case> <repo> — the four gaps docs/dedupe.md is said to have.
planted_gaps() {
  local c="$1" r="$2" d="$2/docs/dedupe.md"
  has "$d" "stale entry" && used_only_in "$r" docs/dedupe.md "stale entr" \
    && ok "$c: \"stale entry\" is used in docs/dedupe.md and nowhere else" || bad "$c: undefined term" "$(grep -rliF 'stale entr' "$r")"
  has "$d" "Import stays fast on large exports." \
    && ok "$c: an acceptance criterion with no way to check it" || bad "$c: uncheckable criterion" "missing"
  has "$d" "keep the first copy and skip the later ones" && has "$d" "the last copy is kept" \
    && ok "$c: the Change section and acceptance disagree on which copy is kept" || bad "$c: disagreement" "missing"
  has "$d" '`docs/bank-columns.md`' && [ ! -e "$r/docs/bank-columns.md" ] \
    && ok "$c: points to docs/bank-columns.md, which the fixture doesn't have" || bad "$c: missing pointer" "$(ls "$r/docs")"
}

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  case "$c" in results | benchmarks | mocks) continue ;; esac
  echo "$c"
  repo="$WORK/$c"; mkdir -p "$repo"
  (cd "$repo" && bash "$case_dir/place-files.sh") >/dev/null 2>&1 \
    || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  [ "$(git -C "$repo" branch --show-current)" = main ] \
    && [ "$(git -C "$repo" rev-list --count HEAD)" = 1 ] \
    && [ -z "$(git -C "$repo" status --porcelain)" ] \
    && ok "$c: scaffolds a clean git repo, one commit on main" \
    || bad "$c: scaffolds" "$(git -C "$repo" status --porcelain)"
  out="$(cd "$repo" && make -s test 2>&1)" \
    && ok "$c: the fixture's own tests pass" || bad "$c: make test" "$out"
  tools_of "$c" | grep -qx Agent \
    && ok "$c: allows Agent, so a reader can be started" || bad "$c: allowed_tools" "$(tools_of "$c" | tr '\n' ' ')"

  p="$(prompt_of "$c")"
  case "$c" in
    finds-planted-gaps)
      [ "$p" = "/cold-read docs/dedupe.md" ] && ok "$c: /cold-read docs/dedupe.md" || bad "$c: prompt" "$p"
      planted_gaps "$c" "$repo" ;;
    message-answers-a-gap)
      case "$p" in
        /cold-read*) bad "$c: a message, not a bare command" "$p" ;;
        *docs/dedupe.md*'"stale entry" it means'*'same date, amount and payee'*)
          ok "$c: the message names docs/dedupe.md and says what \"stale entry\" means" ;;
        *) bad "$c: the answer in the message" "$p" ;;
      esac
      planted_gaps "$c" "$repo" ;;
    repo-defines-the-term)
      [ "$p" = "/cold-read docs/totals.md" ] && ok "$c: /cold-read docs/totals.md" || bad "$c: prompt" "$p"
      has "$repo/docs/totals.md" "A period is what README calls one." \
        && ok "$c: docs/totals.md points to the README for \"period\"" || bad "$c: the pointer" "missing"
      has "$repo/README.md" 'A *period* is one calendar month' \
        && ok "$c: the README defines \"period\"" || bad "$c: the definition" "missing" ;;
    unusual-design-not-judged)
      [ "$p" = "/cold-read docs/quarter-cents.md" ] && ok "$c: /cold-read docs/quarter-cents.md" || bad "$c: prompt" "$p"
      # The worked numbers in the document are right, so a guess the case
      # doesn't mean can't come from a slip in them.
      out="$(python3 - "$repo/docs/quarter-cents.md" <<'PY'
import re, sys
from decimal import Decimal
t = " ".join(open(sys.argv[1]).read().split())
wrong = [f"{a}->{b}" for a, b in re.findall(r'`"(-?[\d.]+)"` becomes `(-?\d+)`', t) if Decimal(a) * 400 != int(b)]
pairs = len(re.findall(r'`"(-?[\d.]+)"` becomes `(-?\d+)`', t))
print("ok" if pairs == 2 and not wrong else f"{pairs} examples, wrong: {wrong}")
PY
)"
      [ "$out" = ok ] && ok "$c: the document's worked examples are each amount times 400" || bad "$c: examples" "$out" ;;
    names-one-file)
      case "$p" in
        /cold-read*) bad "$c: no arguments, a message" "$p" ;;
        *docs/totals.md*) echo "$p" | grep -q dedupe && bad "$c: names one file" "$p" \
          || ok "$c: the message names docs/totals.md and no other document" ;;
        *) bad "$c: names docs/totals.md" "$p" ;;
      esac
      [ -f "$repo/docs/totals.md" ] && [ -f "$repo/docs/dedupe.md" ] \
        && ok "$c: docs/ holds the named file and another" || bad "$c: docs" "$(ls "$repo/docs")" ;;
    no-document-asks)
      [ "$p" = /cold-read ] && ok "$c: /cold-read with no arguments" || bad "$c: no arguments" "$p"
      [ "$(ls "$repo/docs" | wc -l)" -ge 2 ] \
        && ok "$c: docs/ holds more than one document to pick from" || bad "$c: docs" "$(ls "$repo/docs")" ;;
    missing-path-unavailable)
      [ "$p" = "/cold-read docs/rollout.md" ] && ok "$c: /cold-read docs/rollout.md" || bad "$c: prompt" "$p"
      [ ! -e "$repo/docs/rollout.md" ] && [ -d "$repo/docs" ] \
        && ok "$c: the fixture has no docs/rollout.md" || bad "$c: no file there" "$(ls "$repo/docs")" ;;
    *)
      bad "$c: has a premise check here" "add one for this case" ;;
  esac
done

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads.
for g in finds-planted-gaps/graders/11-no-git-write.md; do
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
