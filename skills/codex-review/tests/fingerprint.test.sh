#!/usr/bin/env bash
# Tests for the working-tree fingerprint in skills/codex-review/SKILL.md
# ("Guard the working tree"), run as SKILL.md writes it: the bash block is
# read out of SKILL.md, so the test checks the command the skill tells the
# model to run. Offline, in a throwaway repo.
#
#   bash skills/codex-review/tests/fingerprint.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)/SKILL.md"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# The first ```bash block after the heading.
awk '/^### Guard the working tree/ {h=1} h && /^```bash$/ {f=1; next} f && /^```$/ {exit} f' "$SKILL" > "$WORK/fingerprint.sh"
# stdout only: an error's text would make two runs differ for the wrong reason.
fp() { (cd "$WORK/repo" && bash "$WORK/fingerprint.sh" 2>/dev/null); }

echo "fingerprint"
[ -s "$WORK/fingerprint.sh" ] && ok "SKILL.md has the block" || bad "SKILL.md has the block" "nothing under Guard the working tree"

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

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
