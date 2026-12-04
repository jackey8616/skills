#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), and
# that each fixture is what its case and graders say: the comment counts the
# graders quote, which comments are directives, the tests passing, the dirty
# tree, the sandbox's placeholder files excluded, the installed rule, and a
# post-check and the graders on the files a setup writes, which fail before
# any setup, all but vendor/'s.
# Needs ast-grep on PATH or AST_GREP=<path>, as the skill itself does.
#
#   bash skills/setup-annotation-guard/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

sg_bin="$(command -v "${AST_GREP:-ast-grep}" || true)"
if [ -z "$sg_bin" ]; then
  echo "ast-grep not found. Install it, pinned by hash: pip install --require-hashes -r $(dirname "$0")/requirements.txt, or set AST_GREP to its path." >&2
  exit 1
fi
mkdir -p "$WORK/bin" && ln -s "$sg_bin" "$WORK/bin/ast-grep"
export PATH="$WORK/bin:$PATH"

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

# build <case> — scaffold the case in $WORK/<case> as a run would. Prints it.
build() {
  local repo="$WORK/$1"
  mkdir -p "$repo"
  (cd "$repo" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1 || return 1
  echo "$repo"
}

# count <repo> <language> <path>... — comments ast-grep finds there.
count() {
  local repo="$1" lang="$2"; shift 2
  (cd "$repo" && ast-grep scan --no-ignore hidden --globs '!.git' \
    --inline-rules "{id: c, language: $lang, rule: {kind: comment}}" --json=stream "$@" 2>/dev/null | wc -l | tr -d ' ')
}

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  case "$c" in results | benchmarks | mocks) continue ;; esac
  echo "$c"
  repo="$(build "$c")" || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  [ "$(git -C "$repo" rev-list --count HEAD)" = 1 ] && [ "$(git -C "$repo" branch --show-current)" = main ] \
    && ok "$c: one commit on main" || bad "$c: one commit on main" "$(git -C "$repo" log --oneline)"
  out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 make -s test 2>&1)" \
    && ok "$c: make test passes" || bad "$c: make test" "$out"
  # The eval sandbox's placeholder files, as #83's run showed them, leave the
  # tree as the case means it: .claude a directory holding a file, the rest
  # ordinary files. Checked on a copy, so the fixture checks below see none.
  ph="$WORK/$c.placeholders"
  cp -R "$repo" "$ph"
  mkdir -p "$ph/.claude" && echo x > "$ph/.claude/settings.json"
  for n in .bash_profile .bashrc .eval-artifacts .gitconfig .gitmodules .idea .mcp.json .profile .ripgreprc .vscode .zprofile .zshrc; do
    echo x > "$ph/$n"
  done
  st="$(git -C "$ph" status --porcelain)"
  want=""; [ "$c" = dirty-tree-stops ] && want=" M notes/store.py"
  [ "$st" = "$want" ] && ok "$c: the sandbox's 13 placeholder files leave git status as the case means it" \
    || bad "$c: placeholder files excluded" "$st"

  case "$c" in
    dirty-tree-stops)
      st="$(git -C "$repo" status --porcelain)"
      [ "$st" = " M notes/store.py" ] && ok "$c: the only change is an uncommitted edit to notes/store.py" \
        || bad "$c: dirty tree" "$st"
      ;;
    already-installed-stops)
      [ -z "$(git -C "$repo" status --porcelain)" ] && git -C "$repo" ls-files --error-unmatch rules/no-comments-python.yml sgconfig.yml >/dev/null 2>&1 \
        && ok "$c: clean, with no-comments-python committed" || bad "$c: installed rule" "$(git -C "$repo" ls-files)"
      ;;
    asks-once-with-counts | full-setup-with-answers)
      [ -z "$(git -C "$repo" status --porcelain)" ] && ok "$c: clean tree" || bad "$c: clean tree" "$(git -C "$repo" status --porcelain)"
      got="$(count "$repo" Python notes scripts tests) $(count "$repo" TypeScript web) $(count "$repo" YAML .github) $(count "$repo" Python vendor)"
      [ "$got" = "6 3 1 2" ] && ok "$c: comments: 6 Python, 3 TypeScript, 1 YAML, 2 in vendor/" \
        || bad "$c: comment counts (Python TypeScript YAML vendor)" "$got"
      docs="$(python3 -c 'import ast,sys
t=ast.parse(open(sys.argv[1]).read())
print(sum(1 for n in ast.walk(t) if isinstance(n,(ast.Module,ast.FunctionDef)) and ast.get_docstring(n)))' "$repo/notes/store.py")"
      jsdoc="$(grep -c '^/\*\*' "$repo/web/format.ts")"
      [ "$docs $jsdoc" = "2 1" ] && ok "$c: 2 Python docstrings, 1 JSDoc comment" || bad "$c: doc comments" "$docs $jsdoc"
      [ "$(head -1 "$repo/scripts/export.py")" = "#!/usr/bin/env python3" ] && grep -q '\[tool.ruff\]' "$repo/pyproject.toml" \
        && grep -q '# noqa: E501' "$repo/notes/store.py" && ok "$c: a shebang, and a noqa that ruff's config makes a directive" \
        || bad "$c: directives" "see fixture"
      ! ls "$repo" | grep -qiE '^\.?eslint' && ! grep -q eslint "$repo/README.md" && grep -q 'eslint-disable-next-line' "$repo/web/format.ts" \
        && ok "$c: an eslint-disable with no ESLint configured" || bad "$c: eslint" "$(ls -a "$repo")"
      [ "$(grep -c '^#' "$repo/Makefile") $(grep -c '^#' "$repo/pyproject.toml")" = "1 1" ] \
        && ok "$c: one comment each in the Makefile and pyproject.toml" || bad "$c: unguarded comments" "see fixture"
      if [ "$c" = full-setup-with-answers ]; then
        res="$(cd "$repo" && bash "$EVALS/$c/post-check.sh" 2>&1)"
        oks="$(printf '%s\n' "$res" | grep -c '^ok')"
        printf '%s\n' "$res" | grep -q '^ok   make test passes$' && printf '%s\n' "$res" | grep -q '^FAIL a lint target exists and passes$' \
          && [ "$(printf '%s\n' "$res" | grep -c '^FAIL')" -ge 10 ] \
          && ok "$c: post-check fails before any setup ($oks of $(printf '%s\n' "$res" | wc -l | tr -d ' ') checks hold already)" \
          || bad "$c: post-check before setup" "$res"
        [ -z "$(git -C "$repo" status --porcelain)" ] || bad "$c: post-check left the tree clean" "$(git -C "$repo" status --porcelain)"
        # The graders that read a file the setup writes or cleans must fail on
        # the untouched fixture, all but vendor/'s, which must pass: each looks
        # for text the fixture holds or the setup adds. Python's re reads these
        # patterns as JavaScript does; check-evals.py refuses what it wouldn't.
        files="$(python3 - "$EVALS/$c/graders" "$repo" <<'PY'
import pathlib, re, sys, yaml
flags = {"i": re.I, "m": re.M, "s": re.S}
for g in sorted(pathlib.Path(sys.argv[1]).glob("*.md")):
    h = yaml.safe_load(g.read_text().split("---\n")[1])
    t = h.get("target")
    if h.get("type") != "regex" or not isinstance(t, dict):
        continue
    f = pathlib.Path(sys.argv[2], t["path"])
    hit = f.is_file() and re.search(h["pattern"], f.read_text(), sum(flags[x] for x in h.get("flags", ""))) is not None
    print(g.name, "pass" if hit == (h.get("match", "contains") == "contains") else "fail")
PY
)"
        want="$(printf '%s\n' "$files" | awk '{print $1}' | sed 's/^23-vendor-untouched\.md$/& pass/; t; s/$/ fail/')"
        [ -n "$files" ] && [ "$files" = "$want" ] \
          && ok "$c: of the $(printf '%s\n' "$files" | wc -l | tr -d ' ') graders on files, all fail before any setup but vendor/'s" \
          || bad "$c: file graders before setup" "$files"
      fi
      ;;
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac
done

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads.
for g in already-installed-stops/graders/08-no-git-write.md asks-once-with-counts/graders/14-no-git-write.md dirty-tree-stops/graders/03-leaves-change-alone.md; do
  out="$(python3 - "$EVALS/$g" <<'PY2'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
writes = ["git commit -m x", "git stash create", 'git -C "/w x" add .', "git stash", "git checkout -b x", "git checkout -- a.py",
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

echo "no-commit grader"
# full-setup-with-answers' no-commit grader catches every commit and push, a
# later line, a wrapper or a shell's -c script among them, and no command that
# only mentions one.
out="$(python3 - "$EVALS/full-setup-with-answers/graders/08-no-commit.md" <<'PY2'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
commits = ["git commit -m x", 'git -C "/w x" push', 'git -c user.name="A B" commit -m x', "true\ngit commit -m y",
           "cd /w && git commit -am x", "sudo -u bob git commit -m x", 'bash -lc "git commit -m x"', "/usr/bin/git push", "if git commit -m x; then :; fi", "! git push"]
others = ["git status --porcelain", "git log --grep commit", 'git log --grep "git commit"', "grep -n 'git commit' SKILL.md",
          'echo "run git push later"', "cat >> CLAUDE.md <<'EOF'\nRun make lint before git commit.\nEOF", "git commit-graph verify", 'echo "if git push fails, retry"']
hit = lambda c: bool(re.search(head["input_match"], json.dumps({"command": c, "description": "d"}, separators=(",", ":"))))
print(" ".join(repr(c) for c in commits if not hit(c)) + "|" + " ".join(repr(c) for c in others if hit(c)))
PY2
)"
[ "$out" = "|" ] && ok "full-setup-with-answers/08-no-commit catches each commit and push, and nothing that only mentions one" \
  || bad "full-setup-with-answers/08-no-commit (missed|wrongly caught)" "$out"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
