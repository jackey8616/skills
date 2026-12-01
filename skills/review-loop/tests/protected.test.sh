#!/usr/bin/env bash
# Tests for review-loop's protected paths: the base's
# .agents/review-loop/protected.txt, locked with the requirement as the check
# list is, never the working tree's copy; the protected finding, for a path
# a pathspec matches, added, changed or removed, tracked or untracked; the
# allow-list over it; and a base with no list. Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/protected.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

json_at() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1], encoding="utf-8"))
for k in sys.argv[2].split("."): v = v[int(k)] if isinstance(v, list) else v[k]
print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True))' "$1" "$2"; }
has() { printf '%s\n' "$OUT" | grep -qxF "$1"; }
# protected_repo <dir> [list] — new_repo with a Makefile, scripts/run.sh, and
# the list (default: Makefile and scripts/, with a comment and a blank line)
# committed as .agents/review-loop/protected.txt.
protected_repo() {
  new_repo "$1"
  printf 'test:\n\tpython3 -m pytest\n' > "$REPO/Makefile"
  mkdir -p "$REPO/scripts" "$REPO/.agents/review-loop"
  printf 'echo run\n' > "$REPO/scripts/run.sh"
  printf '%b' "${2:-# what this project protects\nMakefile\n\n  scripts/  \n}" > "$REPO/.agents/review-loop/protected.txt"
  commit_all "protect the Makefile and scripts"
}

echo "lock.sh locks the base's protected.txt"
protected_repo "$WORK/locked repo"
# The tree's copy differs: it must not be what's locked.
printf 'nothing\n' > "$REPO/.agents/review-loop/protected.txt"
lock
[[ "$LOCKED" =~ ^LOCK\ [0-9a-f]{12}\ base=[0-9a-f]{40}\ checks=0\ protected=2\ run=/.+ ]] && [ "$RC" -eq 0 ] \
  && ok "LOCK … protected=2: comments and blank lines skipped, the tree's copy unused" || bad "LOCK protected=" "$OUT"
[ "$(json_at "$RUN/lock.json" protected)" = '["Makefile", "scripts/"]' ] \
  && ok "lock.json holds the pathspecs, trimmed, as the base has them" || bad "lock.json protected" "$(cat "$RUN/lock.json")"
git -C "$REPO" show HEAD:.agents/review-loop/protected.txt | cmp -s - "$RUN/protected.txt" \
  && ok "the run keeps the base's protected.txt byte for byte" || bad "protected.txt copy" "$(cat "$RUN/protected.txt")"
has "lock.sh: protects Makefile" && has "lock.sh: protects scripts/" \
  && ok "lock.sh prints each path it protects" || bad "protects lines" "$OUT"
grep -q '  protected.txt$' "$RUN/ledger.sha256" && ok "the ledger records protected.txt" || bad "ledger" "$(cat "$RUN/ledger.sha256")"
python3 - "$SCRIPTS" "$RUN" <<'PY' && ok "two locks that differ only in protected.txt have different locks, and none is one from before" || bad "lock value" "same"
import json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import review_loop as r
lk = json.load(open(os.path.join(sys.argv[2], "lock.json")))
req = open(os.path.join(sys.argv[2], "requirement.md"), "rb").read()
args = (req, lk["base"], lk["allow"], lk["max_rounds"], lk["checks"], None)
values = [r.lock_value(*args, protected=p) for p in (["Makefile", "scripts/"], ["Makefile"], ["scripts/", "Makefile"], [])]
assert values[0] == lk["lock"], (values[0], lk["lock"])
assert len(set(values)) == 4, values
assert values[3] == r.lock_value(*args), "no protected paths hashes as a lock from before them"
PY
git -C "$REPO" checkout -q -- .agents/review-loop/protected.txt
cp "$RUN/protected.txt" "$WORK/protected.aside"; printf 'Makefile\n' > "$RUN/protected.txt"
gate
[ "$LAST" = "REVIEW-LOOP ERROR reason=lock-changed" ] && ok "the run's protected.txt edited → lock-changed" || bad "edited copy" "$OUT"
cp "$WORK/protected.aside" "$RUN/protected.txt"

echo "a protected.txt lock.sh can't use"
protected_repo "$WORK/bad spec repo" ':(nosuchmagic)Makefile\n'
try_lock
[ "$LAST" = "LOCK fail reason=bad-protected" ] && printf '%s\n' "$OUT" | grep -q 'pathspec git refuses, :(nosuchmagic)Makefile' \
  && [ ! -d "$RUN" ] && ok "a pathspec git refuses → LOCK fail reason=bad-protected, naming it, no run" || bad "bad spec" "$OUT"
protected_repo "$WORK/dir list repo"
git -C "$REPO" rm -q .agents/review-loop/protected.txt
mkdir -p "$REPO/.agents/review-loop/protected.txt"; touch "$REPO/.agents/review-loop/protected.txt/x"; commit_all "a directory"
try_lock
[ "$LAST" = "LOCK fail reason=bad-protected" ] && ok "a directory at protected.txt → LOCK fail reason=bad-protected" || bad "dir" "$OUT"

echo "the protected finding"
protected_repo "$WORK/gate repo"
lock
printf 'test:\n\ttrue\n' > "$REPO/Makefile"
gate
[ "$RC" -ne 0 ] && has "protected Makefile" && [ "$LAST" = "GATE fail reason=integrity findings=1" ] \
  && ok "the Makefile case: its test: target set to true fails the gate, protected Makefile" || bad "Makefile" "$OUT"
git -C "$REPO" checkout -q -- Makefile
rm "$REPO/scripts/run.sh"
gate
has "protected scripts/run.sh" && [ "$LAST" = "GATE fail reason=integrity findings=1" ] \
  && ok "a deletion under a protected directory: protected scripts/run.sh" || bad "deletion" "$OUT"
git -C "$REPO" checkout -q -- scripts/run.sh
printf 'echo new\n' > "$REPO/scripts/new.sh"
gate
case "$LAST" in "REVIEW-LOOP STOPPED round=0 reason=integrity") has "protected scripts/new.sh" \
  && ok "a new untracked file: protected scripts/new.sh, and the third failure in a row stops the run" ;; *) bad "untracked" "$OUT" ;; esac

protected_repo "$WORK/rename repo"
lock
git -C "$REPO" mv Makefile GNUmakefile
gate
has "protected Makefile" && [ "$LAST" = "GATE fail reason=integrity findings=1" ] \
  && ok "a rename away from a protected path: protected Makefile" || bad "rename" "$OUT"

echo "the allow-list covers it"
protected_repo "$WORK/allow repo"
printf 'Retarget the test rule.\nreview-loop-allow: Makefile\n' > "$WORK/allow.txt"
lock --text-file "$WORK/allow.txt"
printf 'test:\n\tpython3 -m pytest -q\n' > "$REPO/Makefile"
printf 'echo new\n' > "$REPO/scripts/new.sh"
gate
has "allowed protected Makefile" && has "protected scripts/new.sh" && [ "$LAST" = "GATE fail reason=integrity findings=1" ] \
  && ok "an allow line passes protected Makefile, and nothing it doesn't name" || bad "allow" "$OUT"
rm "$REPO/scripts/new.sh"
gate
has "allowed protected Makefile" && [[ "$LAST" =~ ^GATE\ pass\ round=1\ .*allowed=1\  ]] \
  && ok "with only the allowed path changed, GATE pass … allowed=1" || bad "allowed pass" "$OUT"
grep -qF -- '- protected `Makefile`' "$RUN/round-1/prompt.md" \
  && ok "prompt.md lists it under what review-loop-allow let through" || bad "prompt" "$(cat "$RUN/round-1/prompt.md")"

echo "no protected.txt on the base"
new_repo "$WORK/plain repo"
printf 'test:\n\tpython3 -m pytest\n' > "$REPO/Makefile"; commit_all "a Makefile"
lock
case "$LOCKED" in *" protected=0 run="*) ok "LOCK … protected=0" ;; *) bad "protected=0" "$LOCKED" ;; esac
[ ! -e "$RUN/protected.txt" ] && [ "$(json_at "$RUN/lock.json" protected)" = "[]" ] \
  && ok "no protected.txt in the run, and an empty list in lock.json" || bad "no list" "$(ls "$RUN")"
printf 'test:\n\ttrue\n' > "$REPO/Makefile"
gate
[[ "$LAST" =~ ^GATE\ pass\ round=1\  ]] && ! printf '%s\n' "$OUT" | grep -q '^protected ' \
  && ok "the gate behaves as before: the Makefile edit passes" || bad "as before" "$OUT"
new_repo "$WORK/tree list repo"
lock
mkdir -p "$REPO/.agents/review-loop"; printf 'calc.py\n' > "$REPO/.agents/review-loop/protected.txt"
echo "# edit" >> "$REPO/calc.py"
gate
has "gate-config .agents/review-loop/protected.txt" && ! has "protected calc.py" \
  && ok "a protected.txt only in the tree protects nothing, and is a gate-config finding" || bad "tree list" "$OUT"

finish
