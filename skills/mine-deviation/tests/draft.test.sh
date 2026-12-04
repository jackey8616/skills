#!/usr/bin/env bash
# Offline tests for scripts/draft.sh, which writes an issue draft outside any
# repository: the draft written byte for byte where it says, printed back with
# one status line last; the same name replacing it; and each refusal, with
# nothing written.
#
#   bash skills/mine-deviation/tests/draft.test.sh
set -uo pipefail

DRAFT="$(cd "$(dirname "$0")/.." && pwd)/scripts/draft.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
WORK="$(cd "$WORK" && pwd -P)"

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# A repo the draft must stay out of, where each run starts.
git init -q "$WORK/repo"
reset() { rm -rf "$WORK/tmp" "$WORK/home" && mkdir -p "$WORK/tmp"; }

# run <stdin> <args…> — draft.sh from inside the repo, TMPDIR at $WORK/tmp.
# Output in $OUT, exit status in $RC; extra environment through $ENV_EXTRA.
run() {
  local input="$1"; shift
  RC=0
  OUT="$(cd "$WORK/repo" && printf '%s' "$input" | env TMPDIR="$WORK/tmp" ${ENV_EXTRA:-} bash "$DRAFT" "$@" 2>&1)" || RC=$?
}
sum() { sha256sum "$1" | cut -c1-12; }
repo_clean() { [ -z "$(git -C "$WORK/repo" status --porcelain --ignored)" ]; }

draft='ship-check: said done without running the tests

- Step: "1. Run the project'"'"'s test command (`make test`)."
- To reproduce: a change, then done without make test
- Environment: Claude Code; skill ship-check @ main
- Already filed: not checked
'

echo "writes the draft"
reset; run "$draft" ship-check-tests
p="$WORK/tmp/mine-deviation/ship-check-tests.md"
[ "$RC" -eq 0 ] && [ -f "$p" ] && [ "$(cat "$p"; printf x)" = "${draft}x" ] \
  && ok "the draft, byte for byte, at \$TMPDIR/mine-deviation/<name>.md" || bad "written" "rc=$RC out=$OUT"
[ "$OUT" = "${draft}DRAFT written path=$p sha256=$(sum "$p")" ] \
  && ok "prints the draft, then the status line with its path and sha256" || bad "output" "$OUT"
[ "$(printf '%s\n' "$OUT" | tail -n 1)" = "DRAFT written path=$p sha256=$(sum "$p")" ] \
  && ok "the status line is last" || bad "last line" "$OUT"
repo_clean && ok "the repo it ran in is untouched" || bad "repo" "$(git -C "$WORK/repo" status --porcelain --ignored)"

run "second version" ship-check-tests
[ "$RC" -eq 0 ] && [ "$(cat "$p")" = "second version" ] \
  && [ "$OUT" = "second version
DRAFT written path=$p sha256=$(sum "$p")" ] \
  && ok "the same name replaces it; a draft with no final newline gets one in the output only" || bad "replace" "rc=$RC out=$OUT"

reset; ENV_EXTRA="MINE_DEVIATION_HOME=$WORK/home/drafts" run "$draft" x1
[ "$RC" -eq 0 ] && [ -f "$WORK/home/drafts/x1.md" ] && [ ! -e "$WORK/tmp/mine-deviation" ] \
  && ok "MINE_DEVIATION_HOME replaces the directory" || bad "home" "rc=$RC out=$OUT"
reset; ENV_EXTRA="TMPDIR=" run "$draft" x1
[ "$RC" -eq 0 ] && printf '%s' "$OUT" | grep -q '^DRAFT written path=/tmp/mine-deviation/x1.md ' \
  && ok "an empty TMPDIR falls back to /tmp" || bad "fallback" "rc=$RC out=$OUT"
rm -f /tmp/mine-deviation/x1.md; rmdir /tmp/mine-deviation 2>/dev/null

echo "refusals: exit 2, one status line, nothing written"
refused() {  # <what> <reason> <stdin> <args…>
  local what="$1" why="$2" input="$3"; shift 3
  reset
  run "$input" "$@"
  [ "$RC" -eq 2 ] && [ "$OUT" = "DRAFT refused reason=$why" ] && [ -z "$(find "$WORK/tmp" "$WORK/home" -mindepth 1 2>/dev/null)" ] && repo_clean \
    && ok "$what" || bad "$what" "rc=$RC out=$OUT"
}
refused "no name" usage "$draft"
refused "two names" usage "$draft" a b
for n in "Ship" "../x" "a/b" "-a" "a b" "a.md" ""; do
  refused "a bad name: '$n'" bad-name "$draft" "$n"
done
refused "an empty draft" empty "" x1
refused "a draft of only spaces and newlines" empty $'  \n\n' x1
ENV_EXTRA="MINE_DEVIATION_HOME=$WORK/repo/drafts" refused "a directory inside a git work tree" in-repo "$draft" x1
[ ! -e "$WORK/repo/drafts" ] && ok "and it doesn't create that directory" || bad "in-repo dir" "created"
ENV_EXTRA="TMPDIR=$WORK/repo/tmp" refused "a TMPDIR inside a git work tree" in-repo "$draft" x1
ENV_EXTRA="MINE_DEVIATION_HOME=$WORK/repo" refused "the repo itself" in-repo "$draft" x1

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
