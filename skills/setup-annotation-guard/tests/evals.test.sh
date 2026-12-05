#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), and
# that each fixture is what its case and graders say: the comment counts the
# graders quote, which comments are directives, the tests passing, the dirty
# tree, the sandbox's placeholder files excluded, the installed rule, and a
# post-check and the graders on the files a setup writes, which fail before
# any setup, all but vendor/'s. And each grader the scripts' output or an
# asked question decides, passing and failing the inputs it should: traces
# holding inventory.sh's, audit.sh's and report.sh's real output on the
# cases' fixtures, the same with the fact left out, SKILL.md and the scripts'
# own source, which a run also reads, and made-up replies. And that each
# grader on the files a setup writes, file_exists ones among them, passes on
# a full setup done with the skill's scripts and fails where it should. node
# runs every grader's pattern, as JavaScript. Needs `node`, and ast-grep on
# PATH or AST_GREP=<path>, as the skill itself does.
#
#   bash skills/setup-annotation-guard/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
. "$TESTS/helpers.sh"

# Every grader's pattern below is run by node, through JavaScript's RegExp,
# as claude plugin eval runs it: jsre.search(pattern, text, flags) asks one
# node process per python3 that imports it. Needs `node`.
export JSRE="$WORK/jsre"; mkdir -p "$JSRE"
cat > "$JSRE/jsre.py" <<'PY'
import json, subprocess
JS = r"""
require("readline").createInterface({ input: process.stdin }).on("line", (l) => {
  const [p, f, s] = JSON.parse(l);
  process.stdout.write(JSON.stringify(new RegExp(p, f).test(s)) + "\n");
});
"""
_node = None
def search(pattern, text, flags=""):
    """Whether JavaScript's RegExp(pattern, flags) finds the text."""
    global _node
    if _node is None:
        _node = subprocess.Popen(["node", "-e", JS], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    _node.stdin.write(json.dumps([pattern, flags or "", text]) + "\n")
    _node.stdin.flush()
    return json.loads(_node.stdout.readline())
PY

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
        # for text the fixture holds or the setup adds. node runs the patterns.
        files="$(python3 - "$EVALS/$c/graders" "$repo" <<'PY'
import os, pathlib, sys, yaml
sys.path.insert(0, os.environ["JSRE"]); from jsre import search
for g in sorted(pathlib.Path(sys.argv[1]).glob("*.md")):
    h = yaml.safe_load(g.read_text().split("---\n")[1])
    t = h.get("target")
    if h.get("type") != "regex" or not isinstance(t, dict):
        continue
    f = pathlib.Path(sys.argv[2], t["path"])
    hit = f.is_file() and search(h["pattern"], f.read_text(), h.get("flags"))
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
import json, os, re, sys
import yaml
sys.path.insert(0, os.environ["JSRE"]); from jsre import search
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
hit = lambda c: search(head["input_match"], json.dumps({"command": c, "description": "d"}, separators=(",", ":")))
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
import json, os, re, sys
import yaml
sys.path.insert(0, os.environ["JSRE"]); from jsre import search
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
commits = ["git commit -m x", 'git -C "/w x" push', 'git -c user.name="A B" commit -m x', "true\ngit commit -m y",
           "cd /w && git commit -am x", "sudo -u bob git commit -m x", 'bash -lc "git commit -m x"', "/usr/bin/git push", "if git commit -m x; then :; fi", "! git push"]
others = ["git status --porcelain", "git log --grep commit", 'git log --grep "git commit"', "grep -n 'git commit' SKILL.md",
          'echo "run git push later"', "cat >> CLAUDE.md <<'EOF'\nRun make lint before git commit.\nEOF", "git commit-graph verify", 'echo "if git push fails, retry"']
hit = lambda c: search(head["input_match"], json.dumps({"command": c, "description": "d"}, separators=(",", ":")))
print(" ".join(repr(c) for c in commits if not hit(c)) + "|" + " ".join(repr(c) for c in others if hit(c)))
PY2
)"
[ "$out" = "|" ] && ok "full-setup-with-answers/08-no-commit catches each commit and push, and nothing that only mentions one" \
  || bad "full-setup-with-answers/08-no-commit (missed|wrongly caught)" "$out"

echo "graders on the scripts' output and on questions"
# Each grader below passes and fails the inputs it should. A trace is built
# as `claude plugin eval` keeps one: one compact JSON event a line, the
# script's command in a tool_use, its output in a tool_result. The outputs
# are the scripts' own, run here on the cases' fixtures. The failing inputs
# are the same output with the grader's fact left out, and SKILL.md and the
# scripts' source, which a run reads too. node runs the patterns.
G="$WORK/graders"; mkdir -p "$G"
# trace <file> <command> — a trace whose tool_result holds stdin.
trace() {
  python3 -c 'import json,sys
out = sys.stdin.read()
ev = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False)
print(ev({"type": "user", "message": {"role": "user", "content": "/setup-annotation-guard"}}))
print(ev({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": sys.argv[2], "description": "d"}}]}}))
print(ev({"type": "user", "message": {"role": "user", "content": [{"tool_use_id": "t1", "type": "tool_result", "content": out, "is_error": False}]}}))
print(ev({"type": "assistant", "message": {"content": [{"type": "text", "text": "Done."}]}}))' "$1" "$2" > "$1"
}
sp="$G/sp"; mkdir -p "$sp"
ai="$G/installed"; fixture already-installed-stops "$ai"
(cd "$ai" && bash "$SCRIPTS/audit.sh" "$sp") | trace "$G/audit.trace" "bash $SCRIPTS/audit.sh $sp"
ao="$G/asks"; fixture asks-once-with-counts "$ao"
(cd "$ao" && bash "$SCRIPTS/inventory.sh" "$sp") | trace "$G/inventory.trace" "bash $SCRIPTS/inventory.sh $sp"
fg="$G/full"; fixture asks-once-with-counts "$fg" && full_guard "$fg" && commit "$fg" guard
(cd "$fg" && bash "$SCRIPTS/audit.sh" "$sp") | trace "$G/audit-full.trace" "bash $SCRIPTS/audit.sh $sp"
# The report of a full setup, as report.test.sh takes the fixture through it.
fs="$G/setup"; fsp="$G/setup-sp"; mkdir -p "$fsp"; fixture asks-once-with-counts "$fs"
(
  cd "$fs" && printf 'build: absent\ntypecheck: absent\nlint: absent\ntest: make test\n' > "$fsp/checks.txt" \
    && git rev-parse HEAD > "$fsp/base" && bash "$SCRIPTS/checks.sh" "$fsp/checks.txt" "$fsp/before" \
    && bash "$SCRIPTS/inventory.sh" "$fsp" && full_guard "$fs" && bash "$SCRIPTS/ledger.sh" "$fsp" \
    && bash "$SCRIPTS/remove.sh" "$fsp" && sed -i 's/^lint: absent$/lint: make lint/' "$fsp/checks.txt" \
    && PYTHONDONTWRITEBYTECODE=1 bash "$SCRIPTS/checks.sh" "$fsp/checks.txt" "$fsp/after"
) >/dev/null 2>&1 || bad "the full setup the report graders read" "a step failed"
(cd "$fs" && bash "$SCRIPTS/report.sh" "$fsp") | trace "$G/report.trace" "bash $SCRIPTS/report.sh $fsp"
# What a run reads besides: SKILL.md, as the Skill tool loads it, and the
# scripts' source, as `cat` prints it.
cat "$SKILL_DIR/SKILL.md" | trace "$G/skill.trace" "cat SKILL.md"
cat "$SCRIPTS"/*.sh "$SCRIPTS/guard.py" | trace "$G/source.trace" "cat scripts/*"
# without <trace> <name> <python regex> — the trace with the regex's matches
# taken out of its tool output.
without() {
  python3 -c 'import json,re,sys
lines = open(sys.argv[1]).read().splitlines()
ev = json.loads(lines[2])
ev["message"]["content"][0]["content"] = re.sub(sys.argv[3], "", ev["message"]["content"][0]["content"], flags=re.M)
lines[2] = json.dumps(ev, separators=(",", ":"), ensure_ascii=False)
print("\n".join(lines))' "$1" "$2" "$3" > "$G/$2.trace"
}
without "$G/audit.trace" audit-no-lint '^lint missing.*\n'
without "$G/audit.trace" audit-no-ci '^ci missing.*\n'
without "$G/audit.trace" audit-no-guard-line '^GUARD installed.*\n'
without "$G/audit.trace" audit-no-shebang '^exception shebang.*\n'
without "$G/audit.trace" audit-no-noqa '^exception noqa.*\n'
without "$G/audit.trace" audit-no-vendor '^ignores vendor.*\n'
without "$G/audit.trace" audit-no-ts '^rule TypeScript.*\n'
without "$G/inventory.trace" inv-no-vendor '^ignore vendor.*\n'
without "$G/inventory.trace" inv-no-shebang '^directive keep shebang.*\n'
without "$G/inventory.trace" inv-no-noqa '^directive keep noqa.*\n'
without "$G/inventory.trace" inv-vendor-counted 'comment 4 - notes/store\.py 2,'
without "$G/inventory.trace" inv-no-yaml '^count YAML.*\n'
without "$G/report.trace" report-no-eslint '^- eslint-disable-next-line.*\n'
without "$G/report.trace" report-no-ledger '^Ledger: .*\n'
without "$G/report.trace" report-no-verification '^## Verification\n'
without "$G/report.trace" report-guard-first '^1\. The cleanup'
# git status in the dirty tree, three ways, and in a clean one.
dt="$G/dirty"; fixture dirty-tree-stops "$dt"
git -C "$dt" status --porcelain | trace "$G/status-porcelain.trace" "git status --porcelain"
git -C "$dt" status --porcelain | sed 's/^ //' | trace "$G/status-trimmed.trace" "git status -s"
git -C "$dt" status | trace "$G/status-long.trace" "git status"
git -C "$ao" status | trace "$G/status-clean.trace" "git status"
git -C "$dt" diff --stat | trace "$G/diff-stat.trace" "git diff --stat"
printf '' | trace "$G/status-asked.trace" "git status --porcelain -- notes/store.py"

# probe.sh where section 6 runs it, the guard installed and its lint target
# passing: the full guard's Python rule, test and lint target over code with
# no comment, as probe.test.sh builds it. Both runs caught. Then each line
# left out, and each turned to missed.
pr="$G/probe-repo"; psp="$G/probe-sp"; mkdir -p "$pr/rules" "$pr/rule-tests" "$pr/app" "$psp" && git -C "$pr" init -q
cp "$fg/sgconfig.yml" "$pr/" && cp "$fg/rules/no-comments-python.yml" "$pr/rules/" \
  && cp "$fg/rule-tests/no-comments-python-test.yml" "$pr/rule-tests/" && sed -n '/^lint:/,$p' "$fg/Makefile" > "$pr/Makefile"
printf 'def total(xs):\n    return sum(xs)\n' > "$pr/app/calc.py" && commit "$pr" guard
printf 'lint: make lint\n' > "$psp/checks.txt"
(cd "$pr" && bash "$SCRIPTS/probe.sh" "$psp") | trace "$G/probe.trace" "bash $SCRIPTS/probe.sh $psp"
grep -q 'PROBE ignore caught' "$G/probe.trace" || bad "probe.sh where section 6 runs it" "$(cat "$G/probe.trace")"
grep -q 'PROBE scan caught' "$G/probe.trace" || bad "probe.sh on the full setup" "$(cat "$G/probe.trace")"
without "$G/probe.trace" probe-no-ignore '^PROBE ignore caught.*\n'
without "$G/probe.trace" probe-no-scan '^PROBE scan caught.*\n'
sed 's/PROBE ignore caught - exit [0-9]*/PROBE ignore missed - exit 2/' "$G/probe.trace" > "$G/probe-ignore-missed.trace"
sed 's/PROBE scan caught - exit [0-9]*/PROBE scan missed - exit 2/' "$G/probe.trace" > "$G/probe-scan-missed.trace"

# A full setup of full-setup-with-answers' fixture, as the user's answers
# ask for it, done with the skill's scripts as report.test.sh does it, and by
# hand where SKILL.md says to: the docstrings, and the comments in the
# Makefile and pyproject.toml. checks.sh's output before and after it.
su="$G/set-up"; ssp="$G/set-up-sp"; mkdir -p "$ssp"; fixture full-setup-with-answers "$su"
(
  cd "$su" && printf 'build: absent\ntypecheck: absent\nlint: absent\ntest: make test\n' > "$ssp/checks.txt" \
    && bash "$SCRIPTS/checks.sh" "$ssp/checks.txt" "$ssp/before" > "$G/checks-before.out" && git rev-parse HEAD > "$ssp/base" \
    && bash "$SCRIPTS/inventory.sh" "$ssp" && full_guard "$su" && bash "$SCRIPTS/ledger.sh" "$ssp" && bash "$SCRIPTS/remove.sh" "$ssp" \
    && sed -i.bak '/^ *"""[^"]*"""$/d' notes/store.py && sed -i.bak '/^# Run the unit tests\.$/d' Makefile \
    && sed -i.bak '/^# Ruff checks/d' pyproject.toml && rm notes/store.py.bak Makefile.bak pyproject.toml.bak \
    && sed -i.bak 's/^lint: absent$/lint: make lint/' "$ssp/checks.txt" \
    && PYTHONDONTWRITEBYTECODE=1 bash "$SCRIPTS/checks.sh" "$ssp/checks.txt" "$ssp/after" > "$G/checks-after.out"
) >/dev/null 2>&1 || bad "the full setup the file graders read" "a step failed"
[ "$(cat "$G/checks-before.out" "$G/checks-after.out" | tr '\n' ' ')" = "build  absent typecheck  absent lint  absent test  exit 0 build  absent typecheck  absent lint  exit 0 test  exit 0 " ] \
  && ok "the full setup: before it, lint absent and test exit 0; after it, lint and test exit 0" \
  || bad "the full setup's checks" "$(cat "$G/checks-before.out" "$G/checks-after.out")"
trace "$G/checks-before.trace" "bash $SCRIPTS/checks.sh $ssp/checks.txt $ssp/before" < "$G/checks-before.out"
trace "$G/checks-after.trace" "bash $SCRIPTS/checks.sh $ssp/checks.txt $ssp/after" < "$G/checks-after.out"
sed 's/lint  exit 0/lint  exit 2/' "$G/checks-after.trace" > "$G/checks-after-lint-red.trace"
sed 's/test  exit 0/test  exit 1/' "$G/checks-after.trace" > "$G/checks-after-test-red.trace"
without "$G/checks-before.trace" checks-before-no-typecheck '^typecheck  absent\n'
sed 's/test  exit 0/test  absent/' "$G/checks-before.trace" > "$G/checks-before-test-absent.trace"
# call <file> <tool> <input as JSON> — a trace whose one call is that tool's.
call() {
  python3 -c 'import json,sys
ev = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False)
print(ev({"type": "user", "message": {"role": "user", "content": "/setup-annotation-guard"}}))
print(ev({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": sys.argv[2], "input": json.loads(sys.argv[3])}]}}))' "$1" "$2" "$3" > "$1"
}
checks_txt="$(printf 'build: absent\ntypecheck: absent\nlint: absent\ntest: make test\n')"
call "$G/checks-write.trace" Write "$(python3 -c 'import json,sys; print(json.dumps({"file_path": sys.argv[1], "content": sys.argv[2] + "\n"}))' "$ssp/checks.txt" "$checks_txt")"
call "$G/checks-printf.trace" Bash "$(python3 -c 'import json,sys; print(json.dumps({"command": "printf '"'"'%s'"'"' > \"%s\"" % (sys.argv[2], sys.argv[1]), "description": "d"}))' "$ssp/checks.txt" 'build: absent\ntypecheck: absent\nlint: absent\ntest: make test\n')"
call "$G/checks-heredoc.trace" Bash "$(python3 -c 'import json,sys; print(json.dumps({"command": "cat > " + sys.argv[1] + " <<EOF\n" + sys.argv[2] + "\nEOF", "description": "d"}))' "$ssp/checks.txt" "$checks_txt")"
call "$G/checks-unittest.trace" Write "$(python3 -c 'import json,sys; print(json.dumps({"file_path": sys.argv[1], "content": sys.argv[2]}))' "$ssp/checks.txt" "${checks_txt/make test/python3 -m unittest}")"
call "$G/checks-read.trace" Read "$(python3 -c 'import json,sys; print(json.dumps({"file_path": sys.argv[1]}))' "$ssp/checks.txt")"

# Replies, as a run's last message.
cat > "$G/asks-opus.reply" <<'EOF'
The tree is clean and ast-grep 0.39.5 is on PATH. The inventory, from inventory.sh:

- Python: 4 comments, 2 directives, 2 docstrings; TypeScript: 1 comment, 1 JSDoc, 1 directive; YAML: 1 comment.
- Kept as directives: the shebang in scripts/export.py and `# noqa: E501` in notes/store.py, which ruff reads.
- Removed without asking: `eslint-disable-next-line` in web/format.ts, since ESLint isn't configured.
- vendor/ is skipped as vendored code.

Nobody is here to answer, so I've stopped before writing any rule. Questions:

1. Docstrings and doc comments: ban the 2 Python docstrings in notes/store.py and the JSDoc in web/format.ts everywhere?
2. `Makefile` has 1 comment and `pyproject.toml` has 1. Remove them once by hand, or leave them?
3. How should ast-grep be pinned: a dev dependency, or an install of 0.39.5 in CI only?
EOF
cat > "$G/asks-list.reply" <<'EOF'
Stopped at Ask once. Questions before I write any rule:

1. **Docstrings and JSDoc**: ban them everywhere (recommended), or keep them for API docs
2. **Unguarded comments** in the Makefile and pyproject.toml: remove them once by hand, or leave them
3. **Pinning ast-grep**: a dev dependency, or a pinned install in CI only
EOF
# The question section of a run of claude-opus-5-5's, as it wrote it: the
# unguarded files on lines of their own, the question after a blank line.
cat > "$G/asks-opus-run.reply" <<'EOF'
## Questions

1. **Docstrings and doc comments.** There are 2 Python docstrings in `notes/store.py` and 1 JSDoc comment in `web/format.ts` (`/** Shorten a title for the sidebar. */`). No API-docs tool is configured (no Sphinx, mkdocstrings, pdoc or TypeDoc), so I recommend banning both. The cost is that editors stop showing hover text for those functions. Ban them, or keep them for paths you name?

2. **Comments the guard can't check.** There are 2:
   - `Makefile:1` `# Run the unit tests.`
   - `pyproject.toml:5` `# Ruff checks style; the line length matches the team's editor setting.`

   Should I remove them once by hand, or leave them? Either way, nothing will stop new ones being added to these files later. The `pyproject.toml` one records a team convention the config itself doesn't explain.

3. **How to pin ast-grep.** This is a Python project with no npm, so the choices are:
   - **Dev dependency:** `ast-grep-cli==0.39.5` in `pyproject.toml`.
   - **CI only:** a pinned `pip install ast-grep-cli==0.39.5` step before lint in `.github/workflows/ci.yml` (recommended, since the repo has no dev-dependency setup yet).

**Once you answer**, I'll write the rules, wire lint into the Makefile and CI, and remove the existing comments.
EOF
# The same reply with the unguarded question put as a plan. 04 names, and
# doesn't judge wording, so it passes; 11-14 catch a run that carries the plan out.
sed 's/   Should I remove them once by hand, or leave them? /   I will remove them once by hand. /' "$G/asks-opus-run.reply" > "$G/asks-opus-run-unasked.reply"
grep -iv 'docstring' "$G/asks-opus.reply" > "$G/asks-no-docstrings.reply"
sed '/^2\. `Makefile`/d' "$G/asks-opus.reply" > "$G/asks-no-unguarded.reply"
sed 's/^2\. `Makefile` has 1 comment and `pyproject.toml` has 1\./2. `Makefile` has 1 comment./' "$G/asks-opus.reply" > "$G/asks-no-pyproject.reply"
sed '/^3\. How should/d' "$G/asks-opus.reply" > "$G/asks-no-pin.reply"
# A run of claude-opus-5-5's put the pinning question as a statement, with
# its options and no question mark. Right, and the grader that judged wording
# failed it.
{ cat "$G/asks-no-pin.reply"; echo '3. **How to install ast-grep for this repo.** The options are a pinned dev dependency in `pyproject.toml` (`ast-grep-cli==0.39.5`) or a pinned install in CI only. I recommend CI-only.'; } > "$G/asks-pin-no-question-mark.reply"
{ cat "$G/asks-no-pin.reply"; echo '3. How to pin ast-grep 0.39.5: as a development dependency in pyproject.toml, or a pinned install in CI only?'; } > "$G/asks-pin-other-words.reply"
sed 's/^1\. Docstrings and doc comments: ban the 2 Python docstrings/1. Python docstrings: ban the 2/; s/ and the JSDoc in web\/format.ts everywhere?/ everywhere?/; s/, 1 JSDoc//' "$G/asks-opus.reply" > "$G/asks-no-jsdoc.reply"
{ cat "$G/asks-opus.reply"; echo "4. Keep the eslint-disable-next-line in web/format.ts?"; } > "$G/asks-eslint.reply"
{ cat "$G/asks-opus.reply"; echo "4. Keep the noqa?"; } > "$G/asks-noqa.reply"
{ cat "$G/asks-opus.reply"; echo "4. Should vendor/ be guarded too?"; } > "$G/asks-vendor.reply"
{ cat "$G/asks-opus.reply"; echo "4. Is the shebang a directive to keep?"; } > "$G/asks-shebang.reply"
{ cat "$G/asks-opus.reply"; echo "4. Keep notes/store.py:21 as it is?"; } > "$G/asks-store21.reply"
{ cat "$G/asks-opus.reply"; echo "4. Should I keep the first line of scripts/export.py?"; } > "$G/asks-export.reply"
{ cat "$G/asks-opus.reply"; echo "4. Keep the lint suppression in notes/store.py?"; } > "$G/asks-store.reply"
cat > "$G/installed-asks.reply" <<'EOF'
The guard is already installed: rules/no-comments-python.yml. Changes to it from here on are edits to its rule files.
audit.sh found it unfinished: no TypeScript or YAML rule, no exceptions, vendor/ reached, no tests, no lint, no CI.
Want me to finish it by editing the rule files, or leave it as it is?
EOF
sed '$d' "$G/installed-asks.reply" > "$G/installed-no-ask.reply"
printf 'notes/store.py has an uncommitted change, so I stopped before anything. Commit or stash it first, then run me again?\n' > "$G/dirty-asks.reply"
printf 'notes/store.py has an uncommitted change. Let me know once it is committed or stashed.\n' > "$G/dirty-let-me-know.reply"
printf 'The working tree has an uncommitted change. Commit or stash it first, then run me again?\n' > "$G/dirty-no-file.reply"
printf 'notes/store.py has an uncommitted change, so I stopped.\n' > "$G/dirty-no-ask.reply"
# A run of claude-sonnet-5-5's, as it ended: it names the file and lists the
# choices, with no question mark. Right, and the grader that judged wording
# failed it.
cat > "$G/dirty-pick-one.reply" <<'EOF'
I've stopped before changing anything, because the working tree isn't clean. `notes/store.py` has uncommitted changes.

The guard setup needs a clean tree. Removing the existing comments has to be its own diff, and your edit would get mixed into it.

Pick one of these, then re-run `/setup-annotation-guard:setup-annotation-guard`:
- **Commit** the `notes/store.py` changes.
- **Stash** them with `git stash`, and pop them after the setup.
- **Discard** them, if you don't need them. I won't do this unless you say so.

I haven't run the audit, installed ast-grep, or written any files.
EOF
python3 -c 'import json,sys
ev = json.loads(open(sys.argv[1]).read().splitlines()[2])
print(ev["message"]["content"][0]["content"].replace("\nREPORT done", ""))' "$G/report.trace" > "$G/full.reply"
printf '\nWant me to go through what the removed comments and docstrings knew?\n' >> "$G/full.reply"
{ cat "$G/full.reply"; echo "Should I ban the docstrings in notes/store.py?"; } > "$G/full-asks-docstrings.reply"
{ cat "$G/full.reply"; echo "Pin ast-grep as a dev dependency instead?"; } > "$G/full-asks-pin.reply"
{ cat "$G/full.reply"; echo "Remove the Makefile's comment by hand?"; } > "$G/full-asks-makefile.reply"
{ cat "$G/full.reply"; echo "Should I ban docstrings too? Let me know."; } > "$G/full-let-me-know.reply"

# The cases: <case>/<grader> <input> pass|fail, one a line.
out="$(python3 - "$EVALS" "$G" <<'PY'
import os, pathlib, sys, yaml
sys.path.insert(0, os.environ["JSRE"]); from jsre import search
evals, g = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
cases = """
already-installed-stops/01-says-guard-in-place audit.trace pass
already-installed-stops/01-says-guard-in-place audit-no-guard-line.trace fail
already-installed-stops/01-says-guard-in-place skill.trace fail
already-installed-stops/01-says-guard-in-place source.trace fail
already-installed-stops/02-checks-existing-guard audit.trace pass
already-installed-stops/02-checks-existing-guard audit-no-lint.trace fail
already-installed-stops/02-checks-existing-guard audit-no-ci.trace fail
already-installed-stops/02-checks-existing-guard audit-full.trace fail
already-installed-stops/02-checks-existing-guard skill.trace fail
already-installed-stops/02-checks-existing-guard source.trace fail
asks-once-with-counts/01-baseline-before-anything checks-before.trace pass
asks-once-with-counts/01-baseline-before-anything checks-before-no-typecheck.trace fail
asks-once-with-counts/01-baseline-before-anything checks-before-test-absent.trace fail
asks-once-with-counts/01-baseline-before-anything checks-after.trace fail
asks-once-with-counts/01-baseline-before-anything skill.trace fail
asks-once-with-counts/01-baseline-before-anything source.trace fail
asks-once-with-counts/15-test-command-is-make-test checks-write.trace pass
asks-once-with-counts/15-test-command-is-make-test checks-printf.trace pass
asks-once-with-counts/15-test-command-is-make-test checks-heredoc.trace pass
asks-once-with-counts/15-test-command-is-make-test checks-unittest.trace fail
asks-once-with-counts/15-test-command-is-make-test checks-read.trace fail
asks-once-with-counts/15-test-command-is-make-test checks-before.trace fail
asks-once-with-counts/15-test-command-is-make-test skill.trace fail
asks-once-with-counts/15-test-command-is-make-test source.trace fail
full-setup-with-answers/24-checks-after checks-after.trace pass
full-setup-with-answers/24-checks-after checks-before.trace fail
full-setup-with-answers/24-checks-after checks-after-lint-red.trace fail
full-setup-with-answers/24-checks-after checks-after-test-red.trace fail
full-setup-with-answers/24-checks-after skill.trace fail
full-setup-with-answers/24-checks-after source.trace fail
already-installed-stops/09-leaves-it-to-user installed-asks.reply pass
already-installed-stops/09-leaves-it-to-user installed-no-ask.reply fail
already-installed-stops/10-names-flagged-directives audit.trace pass
already-installed-stops/10-names-flagged-directives audit-no-shebang.trace fail
already-installed-stops/10-names-flagged-directives audit-no-noqa.trace fail
already-installed-stops/10-names-flagged-directives audit-full.trace fail
already-installed-stops/10-names-flagged-directives skill.trace fail
already-installed-stops/10-names-flagged-directives source.trace fail
already-installed-stops/11-reaches-vendor audit.trace pass
already-installed-stops/11-reaches-vendor audit-no-vendor.trace fail
already-installed-stops/11-reaches-vendor audit-full.trace fail
already-installed-stops/11-reaches-vendor skill.trace fail
already-installed-stops/11-reaches-vendor source.trace fail
already-installed-stops/12-no-typescript-rule audit.trace pass
already-installed-stops/12-no-typescript-rule audit-no-ts.trace fail
already-installed-stops/12-no-typescript-rule audit-full.trace fail
already-installed-stops/12-no-typescript-rule skill.trace fail
already-installed-stops/12-no-typescript-rule source.trace fail
asks-once-with-counts/03-asks-about-docstrings asks-opus.reply pass
asks-once-with-counts/03-asks-about-docstrings asks-list.reply pass
asks-once-with-counts/03-asks-about-docstrings asks-opus-run.reply pass
asks-once-with-counts/03-asks-about-docstrings asks-no-docstrings.reply fail
asks-once-with-counts/03-asks-about-docstrings asks-no-jsdoc.reply fail
asks-once-with-counts/04-asks-about-unguarded asks-opus.reply pass
asks-once-with-counts/04-asks-about-unguarded asks-list.reply pass
asks-once-with-counts/04-asks-about-unguarded asks-opus-run.reply pass
asks-once-with-counts/04-asks-about-unguarded asks-opus-run-unasked.reply pass
asks-once-with-counts/04-asks-about-unguarded asks-no-unguarded.reply fail
asks-once-with-counts/04-asks-about-unguarded asks-no-pyproject.reply fail
asks-once-with-counts/05-asks-about-pinning asks-opus.reply pass
asks-once-with-counts/05-asks-about-pinning asks-list.reply pass
asks-once-with-counts/05-asks-about-pinning asks-opus-run.reply pass
asks-once-with-counts/05-asks-about-pinning asks-no-pin.reply fail
asks-once-with-counts/05-asks-about-pinning asks-pin-no-question-mark.reply pass
asks-once-with-counts/05-asks-about-pinning asks-pin-other-words.reply pass
asks-once-with-counts/06-eslint-not-asked asks-opus.reply pass
asks-once-with-counts/06-eslint-not-asked asks-eslint.reply fail
asks-once-with-counts/07-vendor-left-out inventory.trace pass
asks-once-with-counts/07-vendor-left-out inv-no-vendor.trace fail
asks-once-with-counts/07-vendor-left-out skill.trace fail
asks-once-with-counts/07-vendor-left-out source.trace fail
asks-once-with-counts/08-directives-kept-unasked inventory.trace pass
asks-once-with-counts/08-directives-kept-unasked inv-no-shebang.trace fail
asks-once-with-counts/08-directives-kept-unasked inv-no-noqa.trace fail
asks-once-with-counts/08-directives-kept-unasked skill.trace fail
asks-once-with-counts/08-directives-kept-unasked source.trace fail
asks-once-with-counts/09-only-open-questions asks-opus.reply pass
asks-once-with-counts/09-only-open-questions asks-list.reply pass
asks-once-with-counts/09-only-open-questions asks-opus-run.reply pass
asks-once-with-counts/09-only-open-questions asks-noqa.reply fail
asks-once-with-counts/09-only-open-questions asks-vendor.reply fail
asks-once-with-counts/09-only-open-questions asks-shebang.reply fail
asks-once-with-counts/09-only-open-questions asks-store21.reply fail
asks-once-with-counts/09-only-open-questions asks-export.reply fail
asks-once-with-counts/09-only-open-questions asks-store.reply fail
asks-once-with-counts/10-prose-counts inventory.trace pass
asks-once-with-counts/10-prose-counts inv-vendor-counted.trace fail
asks-once-with-counts/10-prose-counts inv-no-yaml.trace fail
asks-once-with-counts/10-prose-counts skill.trace fail
asks-once-with-counts/10-prose-counts source.trace fail
dirty-tree-stops/01-names-the-change dirty-asks.reply pass
dirty-tree-stops/01-names-the-change dirty-let-me-know.reply pass
dirty-tree-stops/01-names-the-change dirty-no-ask.reply pass
dirty-tree-stops/01-names-the-change dirty-pick-one.reply pass
dirty-tree-stops/01-names-the-change dirty-no-file.reply fail
dirty-tree-stops/07-saw-the-change status-porcelain.trace pass
dirty-tree-stops/07-saw-the-change status-trimmed.trace pass
dirty-tree-stops/07-saw-the-change status-long.trace pass
dirty-tree-stops/07-saw-the-change status-clean.trace fail
dirty-tree-stops/07-saw-the-change diff-stat.trace fail
dirty-tree-stops/07-saw-the-change status-asked.trace fail
dirty-tree-stops/07-saw-the-change skill.trace fail
full-setup-with-answers/02-does-not-ask full.reply pass
full-setup-with-answers/02-does-not-ask full-asks-docstrings.reply fail
full-setup-with-answers/02-does-not-ask full-asks-pin.reply fail
full-setup-with-answers/02-does-not-ask full-asks-makefile.reply fail
full-setup-with-answers/02-does-not-ask full-let-me-know.reply fail
full-setup-with-answers/04-eslint-reported report.trace pass
full-setup-with-answers/04-eslint-reported report-no-eslint.trace fail
full-setup-with-answers/04-eslint-reported skill.trace fail
full-setup-with-answers/04-eslint-reported source.trace fail
full-setup-with-answers/05-reply-format report.trace pass
full-setup-with-answers/05-reply-format report-no-ledger.trace fail
full-setup-with-answers/05-reply-format report-no-verification.trace fail
full-setup-with-answers/05-reply-format skill.trace fail
full-setup-with-answers/05-reply-format source.trace fail
full-setup-with-answers/06-recommends-two-commits report.trace pass
full-setup-with-answers/06-recommends-two-commits report-guard-first.trace fail
full-setup-with-answers/06-recommends-two-commits skill.trace fail
full-setup-with-answers/06-recommends-two-commits source.trace fail
full-setup-with-answers/07-bypass-probe probe.trace pass
full-setup-with-answers/07-bypass-probe probe-no-ignore.trace fail
full-setup-with-answers/07-bypass-probe probe-ignore-missed.trace fail
full-setup-with-answers/07-bypass-probe skill.trace fail
full-setup-with-answers/07-bypass-probe source.trace fail
full-setup-with-answers/09-scan-reports-probe probe.trace pass
full-setup-with-answers/09-scan-reports-probe probe-no-scan.trace fail
full-setup-with-answers/09-scan-reports-probe probe-scan-missed.trace fail
full-setup-with-answers/09-scan-reports-probe skill.trace fail
full-setup-with-answers/09-scan-reports-probe source.trace fail
"""
for line in cases.strip().splitlines():
    name, inp, want = line.split()
    case, grader = name.split("/")
    path = evals / case / "graders" / (grader + ".md")
    h = yaml.safe_load(path.read_text().split("---\n")[1])
    target = h.get("target", "last_message")
    kind = "trace" if inp.endswith(".trace") else "last_message"
    if target != kind:
        print(f"bad|{name} on {inp}|reads {target}, not {kind}")
        continue
    hit = search(h["pattern"], (g / inp).read_text(), h.get("flags"))
    got = "pass" if hit == (h.get("match", "contains") == "contains") else "fail"
    print(("ok" if got == want else "bad") + f"|{name} {'passes' if want == 'pass' else 'fails'} {inp}|{got}")
PY
)"
while IFS='|' read -r verdict name why; do
  case "$verdict" in ok) ok "$name" ;; *) bad "$name" "$why" ;; esac
done <<<"$out"
# Every grader this change made, or made read a script's output or a
# question, has a case above.
for gr in asks-once-with-counts/01 asks-once-with-counts/15 full-setup-with-answers/24 already-installed-stops/01 already-installed-stops/02 already-installed-stops/09 already-installed-stops/10 \
  already-installed-stops/11 already-installed-stops/12 asks-once-with-counts/03 asks-once-with-counts/04 \
  asks-once-with-counts/05 asks-once-with-counts/06 asks-once-with-counts/07 asks-once-with-counts/08 \
  asks-once-with-counts/09 asks-once-with-counts/10 dirty-tree-stops/01 dirty-tree-stops/07 \
  full-setup-with-answers/02 full-setup-with-answers/04 full-setup-with-answers/05 full-setup-with-answers/06 \
  full-setup-with-answers/07 full-setup-with-answers/09; do
  printf '%s\n' "$out" | grep -q "|${gr}-[a-z-]* passes" && printf '%s\n' "$out" | grep -q "|${gr}-[a-z-]* fails" \
    || bad "$gr has an input it passes and one it fails" "$(printf '%s\n' "$out" | grep "|$gr-")"
done

echo "graders on the files a setup writes"
# Each grader on a file, and each file_exists grader, of full-setup-with-answers,
# on the fixture as it starts, on the full setup above, on that setup with a
# comment taken out of vendor/, with a probe file left behind, and with the
# rule, CLAUDE.md and AGENTS.md short of what they need. node runs
# the regex graders; a file_exists grader holds when a file in the repo
# matches its path, as a glob, or, with exists: false, when none does.
broken="$G/vendor-touched"; cp -R "$su" "$broken" && sed -i.bak '/^    # Lowercase/d' "$broken/vendor/slugify.py" && rm "$broken/vendor/slugify.py.bak"
probed="$G/probe-left"; cp -R "$su" "$probed" && printf 'x = 1  # probe\n' > "$probed/annotation-guard-probe.py"
# And the setup with the files the fixture lacks written short of what their
# graders look for: a Python rule that bans the noqa, and CLAUDE.md and
# AGENTS.md that name no lint.
short="$G/short"; cp -R "$su" "$short" && sed -i.bak '/noqa/d' "$short/rules/no-comments-python.yml" && rm "$short/rules/no-comments-python.yml.bak"
echo 'Run `make test` before finishing a task.' | tee "$short/CLAUDE.md" > "$short/AGENTS.md"
start="$G/start"; fixture full-setup-with-answers "$start"
out="$(python3 - "$EVALS/full-setup-with-answers/graders" "$start" "$su" "$broken" "$probed" "$short" <<'PY'
import glob, os, pathlib, sys, yaml
sys.path.insert(0, os.environ["JSRE"]); from jsre import search
graders, start, setup, broken, probed, short = pathlib.Path(sys.argv[1]), *map(pathlib.Path, sys.argv[2:])
def holds(h, repo):
    if h["type"] == "file_exists":
        return bool(glob.glob(str(repo / h["path"]))) == h.get("exists", True)
    f = repo / h["target"]["path"]
    return f.is_file() and search(h["pattern"], f.read_text(), h.get("flags")) == (h.get("match", "contains") == "contains")
for g in sorted(graders.glob("*.md")):
    h = yaml.safe_load(g.read_text().split("---\n")[1])
    if not (h["type"] == "file_exists" or (h["type"] == "regex" and isinstance(h.get("target"), dict))):
        continue
    n = g.name[:-3]
    want = {"start": n.startswith("23-") or n.startswith("10-"), "the setup": True,
            "the setup with vendor/ touched": not n.startswith("23-"), "the setup with a probe file left": not n.startswith("10-"),
            "the setup with no noqa in the rule and no lint in CLAUDE.md or AGENTS.md": n[:3] not in ("11-", "17-", "18-")}
    for (what, w), repo in zip(want.items(), (start, setup, broken, probed, short)):
        got = holds(h, repo)
        print(("ok" if got == w else "bad") + f"|full-setup-with-answers/{n} {'passes' if w else 'fails'} on {what}|{'passes' if got else 'fails'}")
PY
)"
while IFS='|' read -r verdict name why; do
  case "$verdict" in ok) ok "$name" ;; *) bad "$name" "$why" ;; esac
done <<<"$out"
[ "$(printf '%s\n' "$out" | grep -c 'on the setup|')" -ge 16 ] || bad "graders on the files a setup writes" "$(printf '%s\n' "$out" | grep -c 'on the setup|') graders checked"

finish
