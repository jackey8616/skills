#!/usr/bin/env bash
# Offline tests for scripts/pass.sh: a reader's reply passed on, checked, in a
# temp directory.
#
#   bash skills/cold-read/tests/pass.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
PASS="$SKILL/scripts/pass.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/cold-read-pass.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

DOC="$WORK/docs/dedupe.md"
mkdir -p "$WORK/docs"
printf '# Dedupe\n' > "$DOC"

# run <stdin> <args...> — pass.sh's stdout, from $WORK; exit status in $rc.
run() { local in="$1"; shift; out="$(cd "$WORK" && printf '%s' "$in" | bash "$PASS" "$@" 2>/dev/null)"; rc=$?; }

READ='Guesses I would have to make:

1. **"stale entry"** (Change, line 4): never defined. Readings: same date, or same date and amount.
   - indented, with `code` and "quotes" and a \backslash
2. **Which copy is kept** (Change vs acceptance 3): the first, or the last.

COLD-READ guesses=2'

echo "a read"
run "$READ" docs/dedupe.md
# fp <text> — the fingerprint line for pass.sh's other lines, <text>: the
# sha256 of them, each ended by a newline.
fp() { printf 'COLD-READ sha256=%s' "$(printf '%s\n' "$1" | sha256sum | cut -d' ' -f1)"; }
want="Cold read of $DOC.
$(fp "Cold read of $DOC.

$READ")

$READ"
[ "$rc" -eq 0 ] && [ "$out" = "$want" ] && ok "the document line, its fingerprint, a blank line, then the reply verbatim, down to its count" \
  || bad "verbatim" "rc=$rc $(diff <(echo "$want") <(echo "$out"))"
[ "$(printf '%s\n' "$out" | sed -n 2p)" = "$(fp "$(printf '%s\n' "$out" | sed 2d)")" ] \
  && ok "the fingerprint is the sha256 of every other line printed" || bad "fingerprint" "$out"
run "${READ/the first, or the last/the last, or the first}" docs/dedupe.md
[ "$(printf '%s\n' "$out" | sed -n 2p)" != "$(printf '%s\n' "$want" | sed -n 2p)" ] \
  && ok "another reply, another fingerprint" || bad "same fingerprint" "$out"
run "$READ" "$DOC"
[ "$(printf '%s\n' "$out" | head -n1)" = "Cold read of $DOC." ] && ok "an absolute path, as given" || bad "absolute" "$out"
run "$READ" --second docs/dedupe.md
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | head -n1)" = "Cold read of $DOC, by a second reader: the first returned no read." ] \
  && [ "$(printf '%s\n' "$out" | sed 1,3d)" = "$READ" ] \
  && [ "$(printf '%s\n' "$out" | sed -n 2p)" = "$(fp "$(printf '%s\n' "$out" | sed 2d)")" ] \
  && ok "--second says a second reader was needed, and passes the reply on the same" || bad "--second" "rc=$rc $out"
run "${READ/COLD-READ guesses=2/\`COLD-READ guesses=2\`}"$'\n\n  \n' docs/dedupe.md
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "COLD-READ guesses=2" ] && [ "$(printf '%s\n' "$out" | sed 1,3d)" = "$READ" ] \
  && ok "backticks around the count and blank lines after it: the last line printed plain" || bad "backticks" "rc=$rc $out"
run "  COLD-READ guesses=0" docs/dedupe.md
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "COLD-READ guesses=0" ] && ok "a read with no guesses" || bad "zero" "rc=$rc $out"

echo "refused"
# refused <label> <stdin> <args...> — exit 1, a PASS refused: line, and no
# count line anywhere in what it printed.
refused() {
  local label="$1"; shift
  run "$@"
  [ "$rc" -eq 1 ] && printf '%s\n' "$out" | head -n1 | grep -q '^PASS refused: ' \
    && ! printf '%s\n' "$out" | grep -q 'COLD-READ guesses=[0-9]' && ok "$label" || bad "$label" "rc=$rc $out"
}
refused "a reply with no COLD-READ guesses=<n> line" "1. stale entry is never defined." docs/dedupe.md
refused "the count, then more after it" "$READ"$'\n\nHope this helps.' docs/dedupe.md
refused "the harness's agent id after the count" "$READ"$'\nagentId: a1 (for resuming)' docs/dedupe.md
refused "a count that isn't a number" "1. x"$'\n'"COLD-READ guesses=two" docs/dedupe.md
refused "COLD-READ unavailable" "COLD-READ unavailable" docs/dedupe.md
refused "an empty reply" "" docs/dedupe.md
run "1. x" --second docs/dedupe.md
[ "$rc" -eq 1 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "COLD-READ unavailable reason=no-read" ] \
  && ok "refused with --second: its last line is COLD-READ unavailable reason=no-read" || bad "--second refused" "rc=$rc $out"

echo "usage"
run "$READ" docs/rollout.md
[ "$rc" -eq 2 ] && ok "no file at the document's path is wrong usage" || bad "no file" "rc=$rc $out"
run "$READ"
[ "$rc" -eq 2 ] && ok "no document is wrong usage" || bad "no document" "rc=$rc $out"

echo "writes no file"
before="$(cd "$WORK" && find . -printf '%p %s %T@\n' | sort)"
run "$READ" docs/dedupe.md
run "1. x" docs/dedupe.md
run "1. x" --second docs/dedupe.md
[ "$(cd "$WORK" && find . -printf '%p %s %T@\n' | sort)" = "$before" ] \
  && ok "no file is written or changed where it runs, a read or refused" || bad "files" "$(cd "$WORK" && find .)"
mkdir -p "$WORK/tmp"
out="$(cd "$WORK" && printf '%s' "$READ" | TMPDIR="$WORK/tmp" bash "$PASS" docs/dedupe.md)"
[ -z "$(ls -A "$WORK/tmp")" ] && ok "nor under \$TMPDIR" || bad "TMPDIR" "$(ls -A "$WORK/tmp")"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
