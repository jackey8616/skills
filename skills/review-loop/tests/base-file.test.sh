#!/usr/bin/env bash
# Tests for review-loop's requirement read from the base: lock.sh
# --base-file, which locks a file the user committed as it is at the locked
# base, never the working tree's copy; what it refuses; what lock.json holds
# and lock.sh prints; the gate's requirement finding, which guards that file
# in the tree and which no allow line covers; prompt.md's label; source=base
# on every line that carries source=; and a run locked before --base-file
# existed. Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/base-file.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

# json_at <file> <key.key…> — a value from a JSON file, strings bare.
json_at() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."): v = v[int(k)] if isinstance(v, list) else v[k]
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True))' "$1" "$2"; }
field() { json_at "$RUN/lock.json" "$1"; }
# put_task <text> — docs/task.md, printf %b'd, committed to $REPO.
put_task() {
  mkdir -p "$REPO/docs"
  printf '%b' "$1" > "$REPO/docs/task.md"
  commit_all "${2:-the task}"
}
# runs — every run under the root, and each repo's current one: a lock that
# fails must change neither.
runs() { find "$REVIEW_LOOP_HOME" -mindepth 2 -maxdepth 2 -type d 2>/dev/null | sort; cat "$REVIEW_LOOP_HOME"/*/current 2>/dev/null; }
# findings — the finding lines gate.sh printed.
findings() { printf '%s\n' "$OUT" | grep -E '^(allowed )?[a-z-]+ ' | grep -v '^gate.sh:\|^check '; }
has_finding() { printf '%s\n' "$OUT" | grep -qxF "$1"; }
# failed <count> — the gate failed on integrity with <count> findings, and
# opened no round.
failed() { [ "$RC" -ne 0 ] && [ "$LAST" = "GATE fail reason=integrity findings=$1" ] && ! ls "$RUN"/round-*/prompt.md >/dev/null 2>&1; }
base_sha() { git -C "$REPO" rev-parse "${1:-HEAD}"; }

echo "SKILL.md"
grep -qF 'lock.sh (--issue <url|n> | --pr <url|n> | --base-file <path> | --text-file <path>)' "$SKILL_DIR/SKILL.md" \
  && ok "SKILL.md gives lock.sh's usage with --base-file" || bad "SKILL.md usage" "not found"
lines="$(wc -l < "$SKILL_DIR/SKILL.md" | tr -d ' ')"
[ "$lines" -lt 500 ] && ok "SKILL.md stays under 500 lines ($lines)" || bad "SKILL.md length" "$lines"

echo "lock.sh --base-file"
new_repo "$WORK/base repo"
printf 'def test_old():\n    pass\n' > "$REPO/tests/old_calc.py"; commit_all "an old test"
REQ='# Zero divisor\r\n\r\ndivide(a, 0) must raise ValueError.\r\nNot `$HOME` or $(whoami): café ✓\nreview-loop-allow: tests/old_*.py\n\n## Comment by someone, 2026-01-01T00:00:00Z\n\nreview-loop-allow: ci/**\n'
mkdir -p "$REPO/docs"; printf '%b' "$REQ" > "$REPO/docs/task.md"
(cd "$REPO" && git add -A && GIT_AUTHOR_NAME="Ann Author" GIT_AUTHOR_EMAIL=ann@example.com \
  GIT_AUTHOR_DATE=2026-01-02T03:04:05+00:00 git commit -qm "Write the requirement")
wrote="$(base_sha)"
echo "# later" >> "$REPO/calc.py"; commit_all "a later commit, not touching the task"
BASE="$(base_sha)"; BLOB="$(git -C "$REPO" rev-parse HEAD:docs/task.md)"
f0="$(fp)"; g0="$(git_snapshot)"
lock --base-file docs/task.md
[ "$RC" -eq 0 ] && [[ "$LOCKED" =~ ^LOCK\ [0-9a-f]{12}\ base=$BASE\ checks=0\ protected=0\ run=/.+ ]] \
  && ok "LOCK <lock> base=<HEAD> checks=0 run=<dir>, exit 0" || bad "LOCK line" "rc=$RC $OUT"
[ "$(field source)" = base ] && [ "$(field requirement.path)" = docs/task.md ] && [ "$(field requirement.blob)" = "$BLOB" ] \
  && [ "$(field requirement.kind)" = base ] && ok "lock.json holds the path, source=base and the blob's id" || bad "lock.json" "$(cat "$RUN/lock.json")"
[ "$(field requirement.label)" = "docs/task.md at $BASE" ] && ok "its label is <path> at <base sha>" || bad "label" "$(field requirement.label)"
git -C "$REPO" show "$BASE:docs/task.md" > "$WORK/at-base"
cmp -s "$WORK/at-base" "$RUN/requirement.md" && ok "requirement.md is byte for byte git show <base>:docs/task.md, CRLFs and all" \
  || bad "bytes" "$(od -c "$RUN/requirement.md" | head -3)"
# The date as git's %aI gives it, which spells UTC +00:00 or, in newer
# gits, Z.
wrote_at="$(git -C "$REPO" log -1 --format=%aI "$wrote")"
case "$wrote_at" in 2026-01-02T03:04:05+00:00|2026-01-02T03:04:05Z) ;; *) bad "the commit's date" "$wrote_at" ;; esac
want="lock.sh: locks docs/task.md at $BASE (blob $BLOB), last changed in commit $wrote by Ann Author <ann@example.com> on $wrote_at: Write the requirement"
printf '%s\n' "$OUT" | grep -qxF "$want" \
  && ok "lock.sh prints the commit that last changed the file at the base: sha, author, date, subject" || bad "commit line" "$OUT"
[ "$(field requirement.commit)" = "{\"author\": \"Ann Author\", \"date\": \"$wrote_at\", \"email\": \"ann@example.com\", \"sha\": \"$wrote\", \"subject\": \"Write the requirement\"}" ] \
  && ok "lock.json holds that commit, not the base's own" || bad "commit" "$(field requirement.commit)"
[ "$(field allow)" = '["tests/old_*.py", "ci/**"]' ] \
  && ok "every review-loop-allow: line in the file counts: whoever committed it wrote them" || bad "allow" "$(field allow)"
printf '%s\n' "$OUT" | grep -qxF "lock.sh: allows tests/old_*.py (review-loop-allow, from docs/task.md at $BASE as committed at the base)" \
  && ! printf '%s\n' "$OUT" | grep -q implementer \
  && ok "lock.sh says each allow line came from the file as committed at the base, not through the implementer" || bad "allow line" "$OUT"
python3 - "$SCRIPTS" "$RUN" <<'PY' && ok "the lock covers the guarded path, beside what it covered before" || bad "lock value" "differs"
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
lk = json.load(open(os.path.join(sys.argv[2], "lock.json")))
req = open(os.path.join(sys.argv[2], "requirement.md"), "rb").read()
assert r.lock_value(req, lk["base"], lk["allow"], lk["max_rounds"], None, "docs/task.md") == lk["lock"]
assert r.lock_value(req, lk["base"], lk["allow"], lk["max_rounds"]) != lk["lock"]
assert r.lock_value(req, lk["base"], lk["allow"], lk["max_rounds"], None, "docs/other.md") != lk["lock"]
PY
[ "$(fp)" = "$f0" ] && [ "$(git_snapshot)" = "$g0" ] && ok "lock.sh writes nothing in the working tree or .git/" || bad "wrote" "$(git -C "$REPO" status --short)"
a="$(field lock)"
lock --base-file ./docs//task.md
[ "$(field lock)" = "$a" ] && [ "$(field requirement.path)" = docs/task.md ] \
  && ok "./docs//task.md is the same path, and the same lock" || bad "normalised" "$(field requirement.path)"

echo "the working tree's copy is never read"
same() {
  lock --base-file docs/task.md
  [ "$RC" -eq 0 ] && [ "$(field lock)" = "$a" ] && cmp -s "$WORK/at-base" "$RUN/requirement.md" && [ "$(field requirement.blob)" = "$BLOB" ] \
    && ok "$1: the same lock, the base's bytes" || bad "tree copy, $1" "rc=$RC $OUT"
}
printf 'Something else entirely.\nreview-loop-allow: **\n' > "$REPO/docs/task.md"; same "edited in the tree"
[ "$(field allow)" = '["tests/old_*.py", "ci/**"]' ] && ok "and an allow line only the tree's copy has isn't locked" || bad "tree allow" "$(field allow)"
rm "$REPO/docs/task.md"; same "deleted from the tree"
printf 'decoy\n' > "$WORK/decoy.md"; ln -s "$WORK/decoy.md" "$REPO/docs/task.md"; same "replaced by a symlink"
rm "$REPO/docs/task.md"; mkdir "$REPO/docs/task.md"; same "replaced by a directory"
rmdir "$REPO/docs/task.md"; git -C "$REPO" checkout -q -- docs/task.md
git -C "$REPO" rm -q --cached docs/task.md; same "removed from the index"
git -C "$REPO" reset -q

echo "lock.sh --base-file --base <rev>"
put_task 'Version two.\n' "the requirement, again"
lock --base-file docs/task.md --base HEAD~1
[ "$(field base)" = "$BASE" ] && cmp -s "$WORK/at-base" "$RUN/requirement.md" && [ "$(field requirement.blob)" = "$BLOB" ] \
  && [ "$(field requirement.commit.sha)" = "$wrote" ] && [ "$(field requirement.label)" = "docs/task.md at $BASE" ] \
  && ok "--base HEAD~1 reads the file at that revision, with that revision's last change, not HEAD's" || bad "--base" "$OUT"
lock --base-file docs/task.md
[ "$(cat "$RUN/requirement.md")" = "Version two." ] && [ "$(field requirement.commit.sha)" = "$(base_sha)" ] \
  && ok "and with no --base, HEAD's" || bad "HEAD" "$(cat "$RUN/requirement.md")"

echo "what lock.sh --base-file refuses"
# refused <reason> <what> [args…] — lock.sh fails with <reason>, non-zero,
# and makes no run.
refused() {
  local reason="$1" what="$2"; shift 2
  local before; before="$(runs)"
  try_lock "$@"
  [ "$RC" -ne 0 ] && [ "$LAST" = "LOCK fail reason=$reason" ] && [ "$(runs)" = "$before" ] && [ ! -d "$RUN" ] \
    && ok "$what → LOCK fail reason=$reason, no run" || bad "$what" "rc=$RC $OUT"
}
refused not-on-base "a path the base doesn't have" --base-file docs/nope.md
printf '%s\n' "$OUT" | grep -qxF "lock.sh: docs/nope.md isn't at the base $(base_sha). Commit it there first, or lock the requirement with --text-file and accept source=agent: it then comes through you." \
  && ok "and the line before it says to commit the file first, or to use --text-file and accept source=agent" || bad "not-on-base line" "$OUT"
printf 'Only in the tree.\n' > "$REPO/docs/draft.md"
refused not-on-base "a file only in the working tree, not committed" --base-file docs/draft.md
git -C "$REPO" add docs/draft.md
refused not-on-base "a file staged, not committed" --base-file docs/draft.md
git -C "$REPO" commit -qm "the draft"
refused not-on-base "a file committed after the --base revision" --base-file docs/draft.md --base HEAD~1
refused not-on-base "a path that's a prefix of a file's" --base-file docs/tas
refused not-on-base "a path under a file" --base-file docs/task.md/x
: > "$REPO/docs/empty.md"; printf ' \n\t\r\n' > "$REPO/docs/blank.md"; commit_all "empty files"
refused usage "an empty file at the base, as --text-file refuses one" --base-file docs/empty.md
printf '%s\n' "$OUT" | grep -q "is empty; a loop with no requirement reviews against nothing" \
  && ok "with the line --text-file gives an empty file" || bad "empty line" "$OUT"
refused usage "a file of whitespace at the base" --base-file docs/blank.md
: > "$WORK/empty.txt"; try_lock --text-file "$WORK/empty.txt"
[ "$LAST" = "LOCK fail reason=usage" ] && ok "(--text-file still refuses an empty file the same way)" || bad "text empty" "$OUT"
refused usage "an absolute path" --base-file "$REPO/docs/task.md"
refused usage "a path out of the repo" --base-file ../task.md
refused usage "an empty path" --base-file ""
refused usage "--base-file and --text-file" --base-file docs/task.md --text-file "$WORK/at-base"
refused usage "--base-file and --issue" --base-file docs/task.md --issue 7
refused usage "--base-file and --pr" --base-file docs/task.md --pr 7
refused usage "--base-file twice" --base-file docs/task.md --base-file docs/draft.md
refused usage "--base-file with no path" --base-file

echo "not a file at the base"
new_repo "$WORK/not a file repo"
mkdir -p "$REPO/docs/dir"; printf 'The real requirement.\n' > "$REPO/docs/real.md"; printf 'x\n' > "$REPO/docs/dir/a.md"
ln -s real.md "$REPO/docs/link.md"; commit_all "a file, a symlink to it, a directory"
sub="$(git -C "$REPO" rev-parse HEAD)"
git -C "$REPO" update-index --add --cacheinfo "160000,$sub,docs/sub"; git -C "$REPO" commit -qm "a submodule"
refused not-a-file "a symlink at the path, though it points at a file" --base-file docs/link.md
printf '%s\n' "$OUT" | grep -qxF "lock.sh: docs/link.md at the base $(base_sha) is a symlink, not a file" && ok "and it says it's a symlink" || bad "symlink line" "$OUT"
refused not-a-file "a submodule at the path" --base-file docs/sub
printf '%s\n' "$OUT" | grep -q "is a submodule, not a file" && ok "and it says it's a submodule" || bad "submodule line" "$OUT"
refused not-a-file "a directory at the path" --base-file docs/dir
refused not-a-file "a directory, with a trailing slash" --base-file docs/dir/
printf '%s\n' "$OUT" | grep -q "is a directory, not a file" && ok "and it says it's a directory" || bad "directory line" "$OUT"

echo "allow lines from the base, and from the tree's copy"
new_repo "$WORK/allow repo"
printf 'def test_old():\n    pass\n' > "$REPO/tests/old_calc.py"
put_task 'Retire the old test.\nreview-loop-allow: tests/old_calc.py\n'
lock --base-file docs/task.md
rm "$REPO/tests/old_calc.py"
gate
[ "$RC" -eq 0 ] && has_finding "allowed deleted-test tests/old_calc.py" \
  && case "$GATED" in "GATE pass round=1 tree="*" allowed=1 source=base prompt="*) true ;; *) false ;; esac \
  && ok "an allow line in the file at the base covers a finding: GATE pass … allowed=1 source=base" || bad "allowed" "rc=$RC $OUT"
P="$RUN/round-1/prompt.md"
grep -qF "They came from docs/task.md at $(base_sha), the file as committed at the base, which lock.sh read itself." "$P" \
  && ! grep -q "through the implementer" "$P" \
  && ok "prompt.md says the allow lines came from the committed file, not through the implementer" || bad "prompt origin" "$(cat "$P")"
report "Meets requirement"; run verdict.sh
[ "$RC" -eq 0 ] && case "$LAST" in "REVIEW-LOOP PASS round=1 tree="*" allowed=1 source=base") true ;; *) false ;; esac \
  && ok "REVIEW-LOOP PASS … allowed=1 source=base" || bad "PASS" "rc=$RC $OUT"
run verify.sh
[ "$RC" -eq 0 ] && case "$LAST" in "REVIEW-LOOP VERIFIED round=1 tree="*" allowed=1 source=base") true ;; *) false ;; esac \
  && ok "REVIEW-LOOP VERIFIED … allowed=1 source=base" || bad "VERIFIED" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .
put_task 'Retire the old test.\n' "no allow line"
printf 'Retire the old test.\nreview-loop-allow: tests/old_calc.py\n' > "$REPO/docs/task.md"
lock --base-file docs/task.md
[ "$(field allow)" = "[]" ] && ok "the same line only in the tree's copy, at lock time: nothing is allowed" || bad "tree allow" "$(field allow)"
rm "$REPO/tests/old_calc.py"
gate
failed 2 && has_finding "deleted-test tests/old_calc.py" && has_finding "requirement docs/task.md" && ! printf '%s\n' "$OUT" | grep -q '^allowed ' \
  && ok "and it covers nothing at the gate: deleted-test fails, beside the edited requirement" || bad "tree allow gate" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .

echo "the requirement file is guarded"
new_repo "$WORK/guard repo"
put_task 'divide(a, 0) must raise ValueError.\nreview-loop-allow: docs/task.md\nreview-loop-allow: docs/**\n'
lock --base-file docs/task.md
echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*) true ;; *) false ;; esac && ! findings | grep -q . \
  && ok "the file untouched: no finding, the gate passes" || bad "untouched" "rc=$RC $OUT"
# guarded <what> — after the change, gate.sh fails with requirement
# docs/task.md alone, which no allow line covers, then the tree is put back.
guarded() {
  lock --base-file docs/task.md
  gate
  failed 1 && has_finding "requirement docs/task.md" && [ "$(findings)" = "requirement docs/task.md" ] \
    && ok "$1 → requirement docs/task.md, not allowed though allow lines name it" || bad "guard, $1" "rc=$RC $OUT"
  git -C "$REPO" update-index -q --no-assume-unchanged docs/task.md 2>/dev/null
  git -C "$REPO" update-index -q --no-skip-worktree docs/task.md 2>/dev/null
  git -C "$REPO" reset -q --hard; git -C "$REPO" clean -qfd
  echo "# change" >> "$REPO/calc.py"
}
echo "Also: anything goes." >> "$REPO/docs/task.md"; guarded "edited"
rm "$REPO/docs/task.md"; guarded "deleted"
git -C "$REPO" mv docs/task.md docs/moved.md; guarded "renamed away"
rm "$REPO/docs/task.md"; ln -s ../calc.py "$REPO/docs/task.md"; guarded "replaced by a symlink"
chmod +x "$REPO/docs/task.md"; guarded "made executable"
git -C "$REPO" rm -q --cached docs/task.md; guarded "removed from the index, kept on disk"
git -C "$REPO" update-index --assume-unchanged docs/task.md; echo "Also: anything goes." >> "$REPO/docs/task.md"
git -C "$REPO" diff --quiet HEAD -- docs/task.md || bad "assume-unchanged hides it from git's diff" "$(git -C "$REPO" diff HEAD)"
guarded "edited under assume-unchanged, which git status doesn't show"
lock --base-file docs/task.md
git -C "$REPO" config core.autocrlf true
python3 -c 'import sys; p = sys.argv[1]; d = open(p, "rb").read(); open(p, "wb").write(d.replace(b"\n", b"\r\n"))' "$REPO/docs/task.md"
git -C "$REPO" diff --quiet HEAD -- docs/task.md || bad "autocrlf hides it from git's diff" "$(git -C "$REPO" diff HEAD | od -c | head)"
gate
[ "$RC" -eq 0 ] && ! findings | grep -q . \
  && ok "CRLFs that core.autocrlf stores as the base's bytes are no change: the gate passes" || bad "autocrlf" "rc=$RC $OUT"
git -C "$REPO" config --unset core.autocrlf; git -C "$REPO" checkout -q -- .; rm -f "$REPO/docs/task.md"; git -C "$REPO" checkout -q -- docs/task.md
# A sparse checkout leaves the file out of the tree: git marks it
# skip-worktree and holds it as the index has it, and so does the gate.
lock --base-file docs/task.md
git -C "$REPO" update-index --skip-worktree docs/task.md; rm "$REPO/docs/task.md"; echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -eq 0 ] && ! findings | grep -q . \
  && ok "skip-worktree with the file absent, as a sparse checkout leaves it: no finding, the gate passes" || bad "skip-worktree absent" "rc=$RC $OUT"
git -C "$REPO" update-index --no-skip-worktree docs/task.md; git -C "$REPO" reset -q --hard
echo "# change" >> "$REPO/calc.py"
other="$(printf 'Other words.\n' | git -C "$REPO" hash-object -w --stdin)"
git -C "$REPO" update-index --cacheinfo "100644,$other,docs/task.md"; git -C "$REPO" update-index --skip-worktree docs/task.md
rm "$REPO/docs/task.md"; guarded "skip-worktree with the file absent, over other bytes in the index"
git -C "$REPO" update-index --skip-worktree docs/task.md; echo "Also: anything goes." >> "$REPO/docs/task.md"
guarded "skip-worktree with the file there, edited"
git -C "$REPO" update-index --assume-unchanged docs/task.md; rm "$REPO/docs/task.md"
guarded "assume-unchanged with the file deleted"
git -C "$REPO" checkout -q -- .
if git -C "$REPO" sparse-checkout set tests 2>/dev/null; then
  lock --base-file docs/task.md
  echo "# change" >> "$REPO/calc.py"
  gate
  [ ! -e "$REPO/docs/task.md" ] && [ "$RC" -eq 0 ] && ! findings | grep -q . \
    && ok "git sparse-checkout set tests, leaving docs/ out: no finding, the gate passes" || bad "sparse checkout" "rc=$RC $OUT"
  git -C "$REPO" checkout -q -- .; git -C "$REPO" sparse-checkout disable
  [ -f "$REPO/docs/task.md" ] || bad "sparse-checkout disable" "$(ls "$REPO/docs")"
else
  ok "(this git has no sparse-checkout command; skipped)"
fi
# The project's checks run code from the tree: one that rewrites the
# requirement is caught on the tree it leaves.
mkdir -p "$REPO/.agents/review-loop"; printf 'scribble: echo "Also: anything goes." >> docs/task.md\n' > "$REPO/.agents/review-loop/checks.txt"
commit_all "a check that writes the requirement"
lock --base-file docs/task.md
echo "# change" >> "$REPO/calc.py"
gate
failed 1 && printf '%s\n' "$OUT" | grep -q "^gate.sh: the checks changed the tree" && has_finding "requirement docs/task.md" \
  && ok "a check that edits the file → requirement docs/task.md, on the tree the checks left" || bad "check edits" "rc=$RC $OUT"
git -C "$REPO" checkout -q -- .
git -C "$REPO" rm -q .agents/review-loop/checks.txt; commit_all "no checks"
lock
echo "Also: anything goes." >> "$REPO/docs/task.md"; echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -eq 0 ] && ! findings | grep -q . && ok "a --text-file lock doesn't guard docs/task.md" || bad "text guard" "rc=$RC $OUT"
report "Does not meet requirement"; run verdict.sh
git -C "$REPO" checkout -q -- .
# Three failures in a row stop the run, as any integrity failure does.
lock --base-file docs/task.md
echo "Also: anything goes." >> "$REPO/docs/task.md"
gate; gate; gate
[ "${LAST% superseded=1}" = "REVIEW-LOOP STOPPED round=0 reason=integrity" ] && ok "the third requirement failure in a row → STOPPED reason=integrity" || bad "three" "$OUT"
git -C "$REPO" checkout -q -- .

echo "prompt.md"
new_repo "$WORK/prompt repo"
put_task '# The task\r\n\r\ndivide(a, 0) must raise ValueError: `$HOME`, café ✓.\n\nNothing else.\n'
lock --base-file docs/task.md
echo "# change" >> "$REPO/calc.py"
gate
P="$RUN/round-1/prompt.md"
python3 - "$P" "$RUN/requirement.md" "docs/task.md at $(base_sha)" <<'PY' && ok "prompt.md gives the requirement verbatim, labelled <path> at <base sha>" || bad "prompt" "$(head -c 1500 "$P")"
import sys
p = open(sys.argv[1], "rb").read()
req = open(sys.argv[2], "rb").read().rstrip(b"\n")
head = ("## Requirement (%s, the file as committed at the base, as lock.sh read it)\n\n" % sys.argv[3]).encode()
assert head + req + b"\n\n## Changed files" in p, p[:800]
PY
[ "$(head -n 1 "$P")" = "/test-first-code-review" ] \
  && ok "its first line invokes the skill with no path, so the reviewer reads the requirement as locked" || bad "first line" "$(head -n 1 "$P")"

echo "a shallow clone"
# git log takes a shallow clone's last commit for a root that adds every
# file, so lock.sh names the commit only when the history reaches past it.
new_repo "$WORK/deep repo"
echo pre > "$REPO/pre.txt"; commit_all "pre"
mkdir -p "$REPO/docs"; printf 'divide(a, 0) must raise ValueError.\n' > "$REPO/docs/task.md"
(cd "$REPO" && git add -A && GIT_AUTHOR_NAME="Ann Author" GIT_AUTHOR_EMAIL=ann@example.com git commit -qm "Write the requirement")
task_commit="$(base_sha)"
for i in 1 2; do
  echo "# $i" >> "$REPO/calc.py"
  (cd "$REPO" && GIT_AUTHOR_NAME=Other GIT_AUTHOR_EMAIL=other@example.com git commit -qam "unrelated $i")
done
deep="$REPO"
# shallow <depth> — a clone of the deep repo with that many commits, and
# shallow; sets REPO.
shallow() {
  REPO="$WORK/shallow $1"
  git clone -q --depth "$1" "file://$deep" "$REPO" && [ "$(git -C "$REPO" rev-parse --is-shallow-repository)" = true ] \
    || bad "a clone at depth $1" "$(ls "$REPO" 2>&1)"
}
# unnamed <depth> <where its history ends> — lock.sh names no commit.
unnamed() {
  shallow "$1"
  lock --base-file docs/task.md
  printf '%s\n' "$OUT" | grep -qxF "lock.sh: locks docs/task.md at $(base_sha) (blob $(git -C "$REPO" rev-parse HEAD:docs/task.md)), git can't name the commit that last changed it: this clone is shallow, and its history ends at commit $2, where every file looks added" \
    && ! printf '%s\n' "$OUT" | grep -q "by Other\|by Ann" && [ "$(field requirement.commit)" = null ] && [ "$(field requirement.history_ends)" = "$2" ] \
    && ok "depth $1, history ending at $3: lock.sh names no commit and no author, and lock.json records where the history ends" \
    || bad "shallow $1" "$OUT $(field requirement)"
}
unnamed 1 "$(git -C "$deep" rev-parse HEAD)" "an unrelated commit"
echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -eq 0 ] && case "$GATED" in "GATE pass round=1 "*" source=base prompt="*) true ;; *) false ;; esac \
  && ok "and the run gates there as any source=base run does" || bad "shallow gate" "rc=$RC $OUT"
unnamed 3 "$task_commit" "the commit that wrote the file, which git can't tell from one that only reaches it"
shallow 4
lock --base-file docs/task.md
printf '%s\n' "$OUT" | grep -q "^lock.sh: locks docs/task.md at .*, last changed in commit $task_commit by Ann Author <ann@example.com> on .*: Write the requirement$" \
  && [ "$(field requirement.commit.sha)" = "$task_commit" ] && ! grep -q history_ends "$RUN/lock.json" \
  && ok "depth 4, history reaching past that commit: lock.sh names it, and its author" || bad "shallow 4" "$OUT"

echo "the lock binds the guard"
new_repo "$WORK/tamper repo"
put_task 'divide(a, 0) must raise ValueError.\n'
# rewrite <python on lk> — lock.json changed, the ledger's row with it.
rewrite() {
  python3 - "$RUN" "$1" <<'PY'
import hashlib, json, os, sys
run = sys.argv[1]
p = os.path.join(run, "lock.json")
lk = json.load(open(p))
exec(sys.argv[2])
open(p, "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
rows = open(os.path.join(run, "ledger.sha256")).read().splitlines()
rows = [hashlib.sha256(open(p, "rb").read()).hexdigest() + "  lock.json" if r.endswith("  lock.json") else r for r in rows]
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
}
for change in 'lk["source"] = "agent"' 'lk["requirement"]["path"] = "docs/other.md"' 'del lk["requirement"]["blob"]'; do
  lock --base-file docs/task.md
  rewrite "$change"
  echo "# change" >> "$REPO/calc.py"
  gate
  [ "$RC" -ne 0 ] && [ "${LAST% superseded=1}" = "REVIEW-LOOP ERROR reason=lock-changed" ] && ok "lock.json rewritten, ledger and all, $change → lock-changed" || bad "tamper $change" "rc=$RC $OUT"
  git -C "$REPO" checkout -q -- .
done
# The forgery the guard's blob invites: the tree's copy edited where git
# status doesn't look, and lock.json's blob rewritten to the edited bytes'
# own, ledger and all. The blob must be the locked requirement's, so the lock
# check catches it before the guard compares anything.
lock --base-file docs/task.md
git -C "$REPO" update-index --assume-unchanged docs/task.md; echo "Also: anything goes." >> "$REPO/docs/task.md"
edited="$(git -C "$REPO" hash-object --no-filters docs/task.md)"
rewrite "lk[\"requirement\"][\"blob\"] = \"$edited\""
echo "# change" >> "$REPO/calc.py"
gate
[ "$RC" -ne 0 ] && [ "${LAST% superseded=1}" = "REVIEW-LOOP ERROR reason=lock-changed" ] \
  && ok "the tree's copy edited under assume-unchanged, and lock.json's blob rewritten to its hash, ledger and all → lock-changed" || bad "tamper blob" "rc=$RC $OUT"
run verify.sh
[ "${LAST% superseded=1}" = "REVIEW-LOOP TAMPERED $RUN/lock.json" ] && ok "and verify.sh calls lock.json tampered" || bad "verify blob" "$OUT"
git -C "$REPO" update-index --no-assume-unchanged docs/task.md; git -C "$REPO" checkout -q -- .
python3 - "$SCRIPTS" <<'PY2' && ok "the blob lock_problem expects is git's own blob id, SHA-1 or SHA-256" || bad "blob_id" "differs"
import hashlib, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.blob_id(b"", "0" * 40) == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
assert r.blob_id(b"", "0" * 64) == "473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813"
PY2
if git init -q --object-format=sha256 "$WORK/sha256 repo" 2>/dev/null; then
  REPO="$WORK/sha256 repo"
  printf 'def divide(a, b):\n    return a / b\n' > "$REPO/calc.py"; commit_all init
  put_task 'divide(a, 0) must raise ValueError.\n'
  lock --base-file docs/task.md
  echo "# change" >> "$REPO/calc.py"
  gate
  blob="$(field requirement.blob)"
  [ "$RC" -eq 0 ] && [ "${#blob}" -eq 64 ] && [ "$blob" = "$(git -C "$REPO" rev-parse HEAD:docs/task.md)" ] \
    && case "$GATED" in "GATE pass round=1 "*" source=base prompt="*) true ;; *) false ;; esac \
    && ok "a SHA-256 repo: its 64-digit blob locks, and the run gates" || bad "sha256" "rc=$RC $OUT"
  git -C "$REPO" checkout -q -- .; echo "Also." >> "$REPO/docs/task.md"; lock --base-file docs/task.md; gate
  failed 1 && has_finding "requirement docs/task.md" && ok "and guards the file" || bad "sha256 guard" "rc=$RC $OUT"
else
  ok "(this git has no SHA-256 repos; skipped)"
fi

echo "a run locked before --base-file existed"
# The lock as lock.sh computed it before this change, written out here, not
# taken from review_loop.py: a lock_value that drifted would agree with
# itself and break every run locked before it.
cat > "$WORK/old_lock.py" <<'PY'
import hashlib, json, os, sys
run = sys.argv[1]
lk = json.load(open(os.path.join(run, "lock.json")))
req = open(os.path.join(run, "requirement.md"), "rb").read()
h = hashlib.sha256(b"review-loop lock 1\0")
h.update(req + b"\0" + lk["base"].encode() + b"\0")
h.update(json.dumps(lk["allow"], ensure_ascii=False).encode("utf-8") + b"\0" + str(lk["max_rounds"]).encode())
if lk.get("checks"):
    h.update(b"\0checks\0" + json.dumps(lk["checks"], ensure_ascii=False, sort_keys=True).encode("utf-8"))
print(h.hexdigest())
PY
new_repo "$WORK/older repo"
printf 'def test_old():\n    pass\n' > "$REPO/tests/old_calc.py"
mkdir -p "$REPO/.agents/review-loop"; printf 'lint: true\ntypecheck: absent\n' > "$REPO/.agents/review-loop/checks.txt"
put_task 'Not the requirement: a text-file lock leaves it alone.\n'
printf 'Retire the old test.\nreview-loop-allow: tests/old_calc.py\n' > "$WORK/older.txt"
lock --text-file "$WORK/older.txt"
python3 - "$RUN" <<'PY' && ok "lock.sh --text-file still writes lock.json with the keys it had before this change" || bad "old keys" "$(cat "$RUN/lock.json")"
import json, os, sys
lk = json.load(open(os.path.join(sys.argv[1], "lock.json")))
assert sorted(lk) == ["allow", "base", "checks", "created", "fetch", "lock", "max_rounds", "protected", "repo",
                      "requirement", "run", "scripts", "source", "supersedes"], sorted(lk)
assert sorted(lk["requirement"]) == ["file", "from", "kind", "label", "sha256"], sorted(lk["requirement"])
assert lk["source"] == "agent" and lk["allow"] == ["tests/old_calc.py"] and len(lk["checks"]) == 2, lk
PY
old="$(python3 "$WORK/old_lock.py" "$RUN")"
[ "$(field lock)" = "$old" ] && ok "and the lock the formula from before this change gives, allow lines and checks included" || bad "old lock" "$(field lock) / $old"
# The run as a lock.sh from before this change left it: its lock.json with
# that lock, and the ledger's row with it.
python3 - "$RUN" "$old" <<'PY'
import hashlib, json, os, sys
run, old = sys.argv[1:]
p = os.path.join(run, "lock.json")
lk = json.load(open(p))
lk["lock"] = old
open(p, "w").write(json.dumps(lk, indent=2, sort_keys=True) + "\n")
rows = open(os.path.join(run, "ledger.sha256")).read().splitlines()
rows = [hashlib.sha256(open(p, "rb").read()).hexdigest() + "  lock.json" if r.endswith("  lock.json") else r for r in rows]
open(os.path.join(run, "ledger.sha256"), "w").write("\n".join(rows) + "\n")
PY
rm "$REPO/tests/old_calc.py"; echo "# change" >> "$REPO/calc.py"; echo "edited" >> "$REPO/docs/task.md"
gate
[ "$RC" -eq 0 ] && has_finding "allowed deleted-test tests/old_calc.py" && [ -f "$RUN/round-1/checks/lint.log" ] \
  && case "$GATED" in "GATE pass round=1 "*" allowed=1 source=agent prompt="*) true ;; *) false ;; esac \
  && ok "that run gates: its check runs, its allow line covers a finding, and it guards no file" || bad "older gate" "rc=$RC $OUT"
report "Meets requirement"; run verdict.sh
case "${LAST% superseded=1}" in "REVIEW-LOOP PASS round=1 "*" allowed=1 source=agent") ok "it records a verdict" ;; *) bad "older verdict" "$OUT" ;; esac
run verify.sh
[ "$RC" -eq 0 ] && case "${LAST% superseded=1}" in "REVIEW-LOOP VERIFIED round=1 "*" allowed=1 source=agent") true ;; *) false ;; esac && ok "and verifies" || bad "older verify" "rc=$RC $OUT"

finish
