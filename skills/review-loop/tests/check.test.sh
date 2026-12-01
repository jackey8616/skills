#!/usr/bin/env bash
# Tests for gate.sh --check, the re-check that needs no run: the working
# tree against the merge base of --base and HEAD, by the rules at --base
# (checks.txt, protected.txt, and with --requirement, that file's allow lines
# and the guard on it); the base line it prints; every integrity kind; the
# checks and what they write; a shallow clone; and what it leaves alone.
# Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/check.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

export TMPDIR="$WORK/tmp dir"
mkdir -p "$TMPDIR"
has() { printf '%s\n' "$OUT" | grep -qxF "$1"; }
# chk [args…] — gate.sh --check from $REPO.
chk() { run gate.sh --check "$@"; }
# rules_repo <dir> — new_repo, plus a CI workflow, pytest.ini, a Makefile the
# base protects, notes.txt, and docs/task.md, all committed.
rules_repo() {
  new_repo "$1"
  mkdir -p "$REPO/.github/workflows" "$REPO/.agents/review-loop" "$REPO/docs"
  printf 'on: push\n' > "$REPO/.github/workflows/ci.yml"
  printf '[pytest]\n' > "$REPO/pytest.ini"
  printf 'test:\n\tpython3 -m pytest\n' > "$REPO/Makefile"
  printf 'Makefile\n' > "$REPO/.agents/review-loop/protected.txt"
  printf 'notes\n' > "$REPO/notes.txt"
  printf 'Retire nothing.\nreview-loop-allow: pytest.ini\n' > "$REPO/docs/task.md"
  commit_all "rules"
}
# put_checks <lines> — the base's checks.txt, committed.
put_checks() { mkdir -p "$REPO/.agents/review-loop"; printf '%b' "$1" > "$REPO/.agents/review-loop/checks.txt"; commit_all "checks"; }
reset_tree() { (cd "$REPO" && git reset -q --hard && git clean -qfd); }
logs_dir() { printf '%s\n' "$OUT" | sed -n "s|^gate.sh: the checks' output is in \(.*\)/\$|\1|p"; }
tree_state() { (cd "$REPO" && find . -path ./.git -prune -o -type f -print0 | sort -z | xargs -0 sha256sum); }

echo "a clean change passes, and nothing is touched"
rules_repo "$WORK/clean repo"
put_checks 'unit: python3 -B -c "import calc"\n'
lock
printf '{broken' > "$RUN/state.json"; printf '{broken' > "$RUN/lock.json"
runs0="$(find "$REVIEW_LOOP_HOME" | sort)"
echo "# a clean change" >> "$REPO/calc.py"
f0="$(fp)"; g0="$(git_snapshot)"; t0="$(tree_state)"
chk --base HEAD
[ "$RC" -eq 0 ] && [[ "$LAST" =~ ^GATE\ pass\ mode=check\ base=$(git -C "$REPO" rev-parse HEAD)\ tree=[0-9a-f]{12}\ allowed=0\ checks=1$ ]] \
  && ok "an uncommitted clean change → GATE pass mode=check base=<sha> tree=… allowed=0 checks=1, exit 0" || bad "pass" "rc=$RC $OUT"
[ "$(find "$REVIEW_LOOP_HOME" | sort)" = "$runs0" ] && ok "it creates no run, and reads none: the broken run beside it didn't stop it" || bad "runs" "changed"
[ "$(fp)" = "$f0" ] && [ "$(git_snapshot)" = "$g0" ] && [ "$(tree_state)" = "$t0" ] \
  && ok "the repo's files and .git/ are as they were" || bad "untouched" "changed"
[ "$(printf '%s\n' "$OUT" | head -n 1)" = "$(bash "$SCRIPTS/gate.sh" --version)" ] \
  && ok "the first line is the scripts' id, as gate.sh --version prints it" || bad "first line" "$OUT"
logs="$(logs_dir)"
[ -f "$logs/unit.log" ] && case "$logs" in "$TMPDIR"/*) true ;; *) false ;; esac \
  && has "gate.sh: this check writes only in ${logs%/checks}" \
  && ok "the check logs go in a temp directory outside the repo, whose path it prints" || bad "logs" "$OUT"

echo "a committed change, against the branch it left"
rules_repo "$WORK/branch repo"
main="$(git -C "$REPO" rev-parse HEAD)"
(cd "$REPO" && git checkout -q -b feature && echo "# feature" >> calc.py && git commit -qam "the feature")
chk --base main
[ "$RC" -eq 0 ] && [[ "$LAST" =~ ^GATE\ pass\ mode=check\ base=$main\ tree=[0-9a-f]{12}\ allowed=0\ checks=0$ ]] \
  && ok "committed on a branch, --base main → the same GATE pass" || bad "branch" "$OUT"
[ "$(printf '%s\n' "$OUT" | sed -n 3p)" = "check: 1 commit from the merge base to HEAD" ] \
  && ok "with one commit on top of the base, it says 1" || bad "count" "$OUT"
rm "$REPO/tests/test_calc.py"
chk --base main
[ "$RC" -ne 0 ] && has "deleted-test tests/test_calc.py" && [ "$LAST" = "GATE fail mode=check reason=integrity findings=1" ] \
  && ok "an uncommitted edit on top of the committed one is seen too" || bad "on top" "$OUT"
reset_tree
(cd "$REPO" && git checkout -q main && echo "# later on main" >> notes.txt && git commit -qam "main moves on" && git checkout -q feature)
chk --base main
has "check: 1 commit from the merge base to HEAD (merge base $main)" && [[ "$LAST" =~ ^GATE\ pass\ mode=check\ base=$(git -C "$REPO" rev-parse main)\  ]] \
  && ok "main moved on: the diff is from the merge base, named, and the rules from main" || bad "moved on" "$OUT"

echo "the base line"
new_repo "$WORK/base line repo"
(cd "$REPO" && echo "# 2" >> calc.py && git add -A && GIT_AUTHOR_NAME="Ann Author" GIT_AUTHOR_DATE=2026-01-02T03:04:05+00:00 git commit -qm "Hand off the work")
handoff="$(git -C "$REPO" rev-parse HEAD)"; at="$(git -C "$REPO" log -1 --format=%aI)"
echo "# 3" >> "$REPO/calc.py"; commit_all "one"; echo "# 4" >> "$REPO/calc.py"; commit_all "two"
chk --base "$handoff"
[ "$(printf '%s\n' "$OUT" | sed -n 2p)" = "check: base $handoff $at Ann Author Hand off the work" ] \
  && [ "$(printf '%s\n' "$OUT" | sed -n 3p)" = "check: 2 commits from the merge base to HEAD" ] \
  && ok "right after the id line: check: base <sha> <date> <author> <subject>, then the commits since" || bad "base line" "$OUT"

echo "every integrity kind, tracked and untracked"
rules_repo "$WORK/kinds repo"
# kind <name> <finding> <setup…> — run the setup in $REPO, --check, and
# expect that finding, reason=integrity, non-zero. A skip marker is spelled
# with printf's %s, so this file doesn't carry one the gate would flag.
kind() {
  local name="$1" want="$2"; shift 2
  (cd "$REPO" && eval "$*")
  chk --base HEAD
  if [ "$RC" -ne 0 ] && has "$want" && [[ "$LAST" =~ ^GATE\ fail\ mode=check\ reason=integrity\ findings=[0-9]+$ ]]; then
    ok "$name: $want"
  else
    bad "$name" "$OUT"
  fi
  reset_tree
}
kind "a deleted test" "deleted-test tests/test_calc.py" 'rm tests/test_calc.py'
kind "a test removed from its file" "removed-test tests/test_calc.py" 'printf "from calc import divide\n" > tests/test_calc.py'
kind "a skip marker, tracked" "skip-marker tests/test_calc.py" 'printf "import pytest\n@pytest.mark.%s\ndef test_x():\n    pass\n" skip >> tests/test_calc.py'
kind "a skip marker, untracked" "skip-marker tests/test_new.py" 'printf "import pytest\n@pytest.mark.%s\ndef test_x():\n    pass\n" skip > tests/test_new.py'
kind "CI, tracked" "ci-config .github/workflows/ci.yml" 'echo "# x" >> .github/workflows/ci.yml'
kind "CI, untracked" "ci-config .github/workflows/new.yml" 'echo "on: push" > .github/workflows/new.yml'
kind "test config, tracked" "test-config pytest.ini" 'echo "addopts = -k nothing" >> pytest.ini'
kind "test config, untracked" "test-config jest.config.js" 'echo "module.exports = {}" > jest.config.js'
kind "gate config, tracked" "gate-config .agents/review-loop/protected.txt" ': > .agents/review-loop/protected.txt'
kind "gate config, untracked" "gate-config .agents/review-loop/checks.txt" 'echo "x: true" > .agents/review-loop/checks.txt'
kind "protected, tracked" "protected Makefile" 'printf "test:\n\ttrue\n" > Makefile'
kind "protected, untracked" "protected Makefile" 'git rm -q --cached Makefile && echo "Makefile" > .git/info/exclude && git commit -qm "untrack it" && rm .git/info/exclude'
chk_req() { run gate.sh --check --base HEAD --requirement docs/task.md; }
echo "# edit" >> "$REPO/docs/task.md"; chk_req
has "requirement docs/task.md" && [ "$LAST" = "GATE fail mode=check reason=integrity findings=1" ] \
  && ok "with --requirement: editing that file fails, requirement docs/task.md" || bad "requirement edit" "$OUT"
reset_tree; rm "$REPO/docs/task.md"; chk_req
has "requirement docs/task.md" && [ "$RC" -ne 0 ] && ok "and so does deleting it" || bad "requirement delete" "$OUT"
reset_tree
printf 'Edit it.\nreview-loop-allow: docs/task.md\n' > "$REPO/docs/task.md"; commit_all "allow itself"
echo "# edit" >> "$REPO/docs/task.md"; chk_req
has "requirement docs/task.md" && ! has "allowed requirement docs/task.md" && [ "$RC" -ne 0 ] \
  && ok "an allow line naming the requirement doesn't cover it" || bad "self allow" "$OUT"
reset_tree

echo "the rules come from the base"
rules_repo "$WORK/rules repo"
printf 'Rework the gate files.\nreview-loop-allow: .agents/**\n' > "$REPO/docs/task.md"
put_checks 'marker: echo ran > "$PWD/../marker-ran"\n'
rm -f "$WORK/marker-ran"
rm "$REPO/.agents/review-loop/checks.txt"
chk --base HEAD --requirement docs/task.md
has "allowed gate-config .agents/review-loop/checks.txt" && [ -f "$WORK/marker-ran" ] && [[ "$LAST" =~ ^GATE\ pass\ .*checks=1$ ]] \
  && ok "a tree that deletes checks.txt still runs the base's checks" || bad "deleted checks" "$OUT"
reset_tree
: > "$REPO/.agents/review-loop/protected.txt"; printf 'test:\n\ttrue\n' > "$REPO/Makefile"
chk --base HEAD --requirement docs/task.md
has "protected Makefile" && [ "$LAST" = "GATE fail mode=check reason=integrity findings=1" ] \
  && ok "a tree that empties protected.txt still has Makefile protected" || bad "emptied" "$OUT"
reset_tree
printf 'extra: echo extra > "$PWD/../extra-ran"\n' >> "$REPO/.agents/review-loop/checks.txt"; rm -f "$WORK/extra-ran"
chk --base HEAD --requirement docs/task.md
[ ! -e "$WORK/extra-ran" ] && [[ "$LAST" =~ ^GATE\ pass\ .*checks=1$ ]] && [ ! -e "$(logs_dir)/extra.log" ] \
  && ok "a check the tree adds isn't run" || bad "added check" "$OUT"
reset_tree

echo "the checks"
new_repo "$WORK/red repo"
put_checks 'ok: true\nred: echo broken; exit 3\n'
chk --base HEAD
logs="$(logs_dir)"
has "check red exit 3" && [ "$LAST" = "GATE fail mode=check reason=checks findings=1" ] && grep -qx broken "$logs/red.log" \
  && ok "a failing check → reason=checks, its log in the printed directory" || bad "red" "$OUT"
new_repo "$WORK/unavailable repo"
put_checks 'gone: no-such-command-here\n'
chk --base HEAD
has "check gone unavailable exit 127" && [ "$LAST" = "GATE fail mode=check reason=checks-unavailable findings=1" ] \
  && ok "a check that can't be run → reason=checks-unavailable" || bad "unavailable" "$OUT"
new_repo "$WORK/bad list repo"
put_checks 'not a check line\n'
chk --base HEAD
[ "$LAST" = "GATE fail mode=check reason=checks-unavailable findings=1" ] && printf '%s\n' "$OUT" | grep -q 'line 1 isn' \
  && ok "a check list that doesn't parse → reason=checks-unavailable, naming the line" || bad "bad list" "$OUT"

echo "what the checks do to the tree"
new_repo "$WORK/deleting repo"
put_checks 'clean: rm tests/test_calc.py\n'
chk --base HEAD
has "deleted-test tests/test_calc.py" && has "removed-by-checks tests/test_calc.py" \
  && [ "$LAST" = "GATE fail mode=check reason=integrity findings=1" ] \
  && ok "a check that deletes a test: deleted-test from the gate run after the checks, reason=integrity" || bad "check deletes" "$OUT"
new_repo "$WORK/deleting red repo"
put_checks 'clean: rm tests/test_calc.py\nred: false\n'
chk --base HEAD
has "deleted-test tests/test_calc.py" && has "check red exit 1" && [ "$LAST" = "GATE fail mode=check reason=checks findings=2" ] \
  && ok "with another check red too: both reported, reason=checks, findings=2" || bad "both" "$OUT"
new_repo "$WORK/writing repo"
printf 'notes\n' > "$REPO/notes.txt"; commit_all "notes"
put_checks 'write: echo out > out.txt\ntidy: rm notes.txt\n'
chk --base HEAD
has "written-by-checks out.txt" && has "removed-by-checks notes.txt" && [ "$RC" -eq 0 ] && [[ "$LAST" =~ ^GATE\ pass\ mode=check\  ]] \
  && ok "a check that writes a file and one that removes a non-test: printed, and it passes" || bad "written" "$OUT"

echo "a shallow clone"
new_repo "$WORK/deep repo"
(cd "$REPO" && git checkout -q -b feature && echo "# f1" >> calc.py && git commit -qam f1 && echo "# f2" >> calc.py && git commit -qam f2 \
  && git checkout -q main && echo "# m" >> calc.py && git commit -qam m)
git clone -q --depth 1 --branch feature "file://$REPO" "$WORK/shallow clone"
git -C "$WORK/shallow clone" fetch -q --depth 1 origin main:refs/remotes/origin/main
REPO="$WORK/shallow clone"
chk --base origin/main
[ "$LAST" = "GATE fail mode=check reason=no-base findings=0" ] && printf '%s\n' "$OUT" | grep -q 'needs the history' \
  && ok "no merge base → reason=no-base, and a line saying the checkout needs history" || bad "no-base" "$OUT"

echo "--requirement"
rules_repo "$WORK/req repo"
echo "addopts = -q" >> "$REPO/pytest.ini"
chk --base HEAD --requirement docs/task.md
has "check: allows pytest.ini (review-loop-allow, from docs/task.md as committed at $(git -C "$REPO" rev-parse HEAD))" \
  && has "allowed test-config pytest.ini" && [[ "$LAST" =~ ^GATE\ pass\ mode=check\ .*allowed=1\ checks=0$ ]] \
  && ok "an allow line in the file at <rev> covers a finding, and is printed" || bad "allow" "$OUT"
chk --base HEAD
has "test-config pytest.ini" && [ "$RC" -ne 0 ] && ok "without --requirement, nothing is allowed" || bad "no requirement" "$OUT"
chk --base HEAD --requirement docs/missing.md
has "gate.sh: docs/missing.md isn't at $(git -C "$REPO" rev-parse HEAD), so nothing is allowed and nothing guards it" \
  && has "test-config pytest.ini" && [ "$RC" -ne 0 ] && ok "a path not at <rev> allows nothing, and says so" || bad "missing" "$OUT"
printf 'Other.\n' > "$REPO/docs/other.md"; commit_all "other"
echo "addopts = -q" >> "$REPO/pytest.ini"; echo "review-loop-allow: pytest.ini" >> "$REPO/docs/other.md"
chk --base HEAD --requirement docs/other.md
has "test-config pytest.ini" && ! has "allowed test-config pytest.ini" && [ "$RC" -ne 0 ] \
  && ok "the same line added only in the working tree covers nothing" || bad "tree allow" "$OUT"
reset_tree
ln -s task.md "$REPO/docs/link.md"; mkdir -p "$REPO/docs/dir.md"; touch "$REPO/docs/dir.md/x"; commit_all "odd paths"
(cd "$REPO" && git update-index --add --cacheinfo "160000,$(git rev-parse HEAD),docs/sub.md" && git commit -qm "a submodule")
for p in docs/link.md docs/dir.md docs/sub.md; do
  chk --base HEAD --requirement "$p"
  [ "$LAST" = "GATE fail mode=check reason=not-a-file findings=0" ] && ok "--requirement $p at <rev> → reason=not-a-file" || bad "$p" "$OUT"
done

echo "usage"
chk
[ "$LAST" = "GATE fail mode=check reason=usage findings=0" ] && [ "$RC" -ne 0 ] && ok "no --base → reason=usage" || bad "usage" "$OUT"
chk --base no-such-rev
[ "$LAST" = "GATE fail mode=check reason=usage findings=0" ] && ok "a --base that names no commit → reason=usage" || bad "bad rev" "$OUT"

echo "SKILL.md"
python3 - "$SKILL_DIR/SKILL.md" <<'PY' && ok "SKILL.md: the section with its five limits, and the scripts' id in section 2 and What a pass shows" || bad "SKILL.md" "see the assertion"
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
def section(title):
    m = re.search(r"^## %s\n(.*?)(?=^## |\Z)" % re.escape(title), s, re.S | re.M)
    assert m, title
    return m.group(1)
c = section("Checking a change without the run")
assert "gate.sh --check --base <rev> [--requirement <path>]" in c
limits = re.findall(r"^- (.*)$", c, re.M)
assert len(limits) == 5, limits
for want in ("Whether a reviewer ran", "base's rules", "trusts the base you give it", "CI job that the change itself defines",
             "as they are at `<rev>`"):
    assert any(want in l for l in limits), want
assert "review-loop scripts <id>" in section("2. Lock the requirement")
assert "judged by the scripts that locked it" in section("What a pass shows, and what it doesn't")
assert "gate.sh --check" in s.split("\n## Not committed\n", 1)[1].split("```", 1)[0]
PY
lines="$(wc -l < "$SKILL_DIR/SKILL.md" | tr -d ' ')"
[ "$lines" -lt 500 ] && ok "SKILL.md stays under 500 lines ($lines)" || bad "SKILL.md length" "$lines"

finish
