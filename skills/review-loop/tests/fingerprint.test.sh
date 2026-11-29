#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/fingerprint.sh, the working-tree
# fingerprint gate.sh and verdict.sh take, and the reviewer takes from the
# round's prompt. Offline, in a throwaway repo.
#
#   bash skills/review-loop/tests/fingerprint.test.sh
set -uo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

cp "$SKILL_DIR/scripts/fingerprint.sh" "$WORK/fingerprint.sh"
# stdout only: an error's text would make two runs differ for the wrong reason.
fp() { (cd "$WORK/repo" && bash "$WORK/fingerprint.sh" 2>/dev/null); }

echo "fingerprint"
python3 - "$SKILL_DIR/scripts" <<'PY' && ok "review_loop.py runs this script, for gate.sh, verdict.sh and the reviewer's prompt" || bad "review_loop.py runs it" "FINGERPRINT isn't this script, or the prompt's command doesn't run it"
import os, shlex, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
assert r.FINGERPRINT == os.path.join(sys.argv[1], "fingerprint.sh"), r.FINGERPRINT
assert r.fingerprint_command().endswith("bash " + shlex.quote(r.FINGERPRINT)), r.fingerprint_command()
PY

mkdir -p "$WORK/repo" && cd "$WORK/repo" && git init -q && echo one > a.txt && git add a.txt \
  && git -c user.name=t -c user.email=t@t commit -qm init && cd - >/dev/null
f0="$(fp)"
[[ "$f0" =~ ^[0-9a-f]{64}$ ]] && ok "prints one sha256" || bad "prints one sha256" "$f0"
[ "$(fp)" = "$f0" ] && ok "same tree, same fingerprint" || bad "same tree, same fingerprint" "$(fp)"

echo two > "$WORK/repo/a.txt"; f1="$(fp)"
[ "$f1" != "$f0" ] && ok "a tracked edit changes it" || bad "a tracked edit changes it" "$f1"

printf 'ab' > "$WORK/repo/u1.txt"; : > "$WORK/repo/u2.txt"; f2="$(fp)"
[ "$f2" != "$f1" ] && ok "new untracked files change it" || bad "new untracked files change it" "$f2"

# Content moved between untracked files, with the same bytes end to end: a
# hash of their contents joined together can't see it; one per file can.
printf 'a' > "$WORK/repo/u1.txt"; printf 'b' > "$WORK/repo/u2.txt"; f3="$(fp)"
[ "$f3" != "$f2" ] && ok "content moved between untracked files changes it" || bad "content moved between untracked files changes it" "$f3"

printf 'b' > "$WORK/repo/u1.txt"; printf 'a' > "$WORK/repo/u2.txt"; f4="$(fp)"
[ "$f4" != "$f3" ] && ok "untracked contents swapped change it" || bad "untracked contents swapped change it" "$f4"

# A path it can't read (a broken symlink, one to a directory) is listed as
# unreadable and the rest are still hashed, as shasum went on past an error.
ln -s missing-target "$WORK/repo/a-broken"; ln -s . "$WORK/repo/a-dir"; echo one > "$WORK/repo/z.txt"
(cd "$WORK/repo" && bash "$WORK/fingerprint.sh" >/dev/null 2>"$WORK/err"); f5="$(fp)"
[[ "$f5" =~ ^[0-9a-f]{64}$ ]] && [ ! -s "$WORK/err" ] && ok "unreadable paths: still one sha256, nothing on stderr" || bad "unreadable paths: still one sha256, nothing on stderr" "$f5 $(cat "$WORK/err")"
echo two > "$WORK/repo/z.txt"; f6="$(fp)"
[ "$f6" != "$f5" ] && ok "a file after an unreadable path, edited, changes it" || bad "a file after an unreadable path, edited, changes it" "$f6"

# Names that aren't UTF-8 or aren't ASCII, with stdio that is ASCII (Python
# 3.6 under a C locale): still hashed, and the files after them too.
printf 'x' > "$WORK/repo/$(printf 'b-\377')"; printf 'x' > "$WORK/repo/b-café"
(cd "$WORK/repo" && PYTHONIOENCODING=ascii bash "$WORK/fingerprint.sh" >/dev/null 2>"$WORK/err"); f7="$(PYTHONIOENCODING=ascii fp)"
[[ "$f7" =~ ^[0-9a-f]{64}$ ]] && [ ! -s "$WORK/err" ] && ok "odd names, ASCII stdio: still one sha256, nothing on stderr" || bad "odd names, ASCII stdio: still one sha256, nothing on stderr" "$f7 $(cat "$WORK/err")"
echo three > "$WORK/repo/z.txt"; f8="$(PYTHONIOENCODING=ascii fp)"
[ "$f8" != "$f7" ] && ok "odd names, ASCII stdio: a file after them, edited, changes it" || bad "odd names, ASCII stdio: a file after them, edited, changes it" "$f8"

# A git on PATH that can't run, as a macOS sandbox refuses the xcrun shim:
# REVIEW_LOOP_GIT names one that can, and the fingerprint is the same.
mkdir -p "$WORK/badgit"
printf '#!/bin/sh\necho "xcode-select: Failed to locate git" >&2\nexit 72\n' > "$WORK/badgit/git"; chmod +x "$WORK/badgit/git"
realgit="$(command -v git)"; want="$(fp)"
got="$(cd "$WORK/repo" && PATH="$WORK/badgit:$PATH" REVIEW_LOOP_GIT="$realgit" bash "$WORK/fingerprint.sh" 2>/dev/null)"
[ "$got" = "$want" ] && ok "a git on PATH that can't run: REVIEW_LOOP_GIT's git gives the same fingerprint" || bad "REVIEW_LOOP_GIT" "$got vs $want"
got="$(cd "$WORK/repo" && REVIEW_LOOP_GIT="$WORK/badgit/git" bash "$WORK/fingerprint.sh" 2>/dev/null)"
[ "$got" = "$want" ] && ok "a REVIEW_LOOP_GIT that can't run: the git on PATH, same fingerprint" || bad "bad REVIEW_LOOP_GIT" "$got vs $want"
# The fallback list, pointed at a stand-in for the Command Line Tools' git: a
# git on PATH that can't run, and no REVIEW_LOOP_GIT, still fingerprints.
mkdir -p "$WORK/clt" && ln -s "$realgit" "$WORK/clt/git"
sed "s|/Library/Developer/CommandLineTools/usr/bin/git|$WORK/clt/git|" "$WORK/fingerprint.sh" > "$WORK/fp-clt.sh"
got="$(cd "$WORK/repo" && env -u REVIEW_LOOP_GIT PATH="$WORK/badgit:$PATH" bash "$WORK/fp-clt.sh" 2>/dev/null)"
[ "$got" = "$want" ] && ok "a git on PATH that can't run, no REVIEW_LOOP_GIT: the Command Line Tools' git, same fingerprint" || bad "fallback" "$got vs $want"
python3 - "$WORK/fingerprint.sh" "$SKILL_DIR/scripts" <<'PY' && ok "its fallback list is review_loop.py's GIT_FALLBACKS" || bad "fallback list" "the two lists differ"
import re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[2])
import review_loop as r
listed = re.search(r"for g in ([^;]*); do", open(sys.argv[1]).read()).group(1).split()
assert tuple(listed) == r.GIT_FALLBACKS, (listed, r.GIT_FALLBACKS)
PY
# No git that runs anywhere: no sha256 at all, a non-zero exit, and why.
sed "s|/Library/Developer/CommandLineTools/usr/bin/git|/nonexistent/clt/git|; s|/Applications/Xcode.app/Contents/Developer/usr/bin/git|/nonexistent/xcode/git|" "$WORK/fingerprint.sh" > "$WORK/fp-none.sh"
got="$(cd "$WORK/repo" && env -u REVIEW_LOOP_GIT PATH="$WORK/badgit:$PATH" bash "$WORK/fp-none.sh" 2>"$WORK/err")"; rc=$?
[ "$rc" -ne 0 ] && [ -z "$got" ] && grep -q "no git here runs" "$WORK/err" \
  && ok "no git that runs: no fingerprint, a non-zero exit, and a line saying so" || bad "no git" "rc=$rc $got $(cat "$WORK/err")"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
