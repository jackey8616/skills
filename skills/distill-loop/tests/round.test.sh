#!/usr/bin/env bash
# Offline tests for scripts/round.sh: a round's file checked, and its count
# line, in a temp directory.
#
#   bash skills/distill-loop/tests/round.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
ROUND="$SKILL/scripts/round.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/distill-loop-round.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# A first round on the messy totals input: three points open.
GOOD='## Wants
What: exact totals from `ledger.py total`, in place of 0.30000000000000004.
Why: float sums print noise.
Limits: `ledger.json` keeps its format.

## Contradictions
- "always two decimal places" against "round them to whole euros".

## Open points
1. Two decimal places, or whole euros?
   Options: (a) two decimal places; (b) whole euros.
   Default: (a), since the input asks for exact totals.
2. **A total per payee, now or later?**
   - **Options:** now; later.
   - **Default:** later.
3. How does a negative total print?
   Options: a leading minus; parentheses.
   Default: a leading minus.'

# file <name> — write stdin to a round file, print its path.
file() { cat > "$WORK/$1.md"; echo "$WORK/$1.md"; }

# run <args...> — round.sh's output; its exit status in $rc.
run() { out="$(bash "$ROUND" "$@" 2>&1)"; rc=$?; }

# edit <python expression on t> — the good round, changed.
edit() { printf '%s' "$GOOD" | python3 -c "import sys; t = sys.stdin.read(); print($1, end='')"; }

# refused <label> <file> <what a line starts with> — exit 1, ROUND refused
# last, and a line above it that starts with the text.
refused() {
  run "$2" 1
  if [ "$rc" -eq 1 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "ROUND refused" ] \
    && printf '%s\n' "$out" | sed '$d' | awk -v p="$3" 'index($0, p) == 1 { f = 1 } END { exit !f }'; then
    ok "$1"
  else
    bad "$1" "rc=$rc $out"
  fi
}

echo "the count"
g="$(printf '%s' "$GOOD" | file good)"
run "$g" 1
[ "$rc" -eq 0 ] && [ "$out" = "ROUND 1 of 10 · 3 points open" ] && ok "round 1: exactly ROUND 1 of 10 · 3 points open" || bad "round 1" "rc=$rc $out"
run "$g" 10
[ "$out" = "ROUND 10 of 10 · 3 points open" ] && ok "round 10, the last within the limit" || bad "round 10" "$out"
run "$g" 11
[ "$rc" -eq 0 ] && [ "$out" = "ROUND 11 of 10 · past the limit · 3 points open" ] && ok "past ten, it says the limit is passed" || bad "round 11" "rc=$rc $out"
one="$(edit 't.split("\n2. ")[0]' | file one)"
run "$one" 2
[ "$out" = "ROUND 2 of 10 · 1 point open" ] && ok "one point: 1 point open" || bad "one point" "$out"
none="$(edit 't.split("## Open points")[0] + "## Open points\nNone\n"' | file none)"
run "$none" 3
[ "$out" = "ROUND 3 of 10 · 0 points open" ] && ok "Open points None: 0 points open" || bad "none open" "$out"
titled="$(edit '"# Round 1\n\n" + t' | file titled)"
run "$titled" 1
[ "$out" = "ROUND 1 of 10 · 3 points open" ] && ok "a # title before the sections is fine" || bad "titled" "$out"
nocontra="$(edit 't.replace("- \"always two decimal places\" against \"round them to whole euros\".", "None")' | file nocontra)"
run "$nocontra" 1
[ "$rc" -eq 0 ] && ok "Contradictions None" || bad "Contradictions None" "rc=$rc $out"

echo "Wants"
refused "no What: line" "$(edit 't.replace("What: exact", "Wanted: exact")' | file nowhat)" "## Wants: no \`What:\` line"
refused "an empty Why:" "$(edit 't.replace("Why: float sums print noise.", "Why:")' | file emptywhy)" "## Wants: \`Why:\` is empty"
refused "no Limits: line" "$(edit 't.replace("Limits: `ledger.json` keeps its format.\n", "")' | file nolimits)" "## Wants: no \`Limits:\` line"
run "$(edit 't.replace("What:", "- **What:**").replace("Why:", "* Why:").replace("Limits:", "**Limits**:")' | file marked)" 1
[ "$rc" -eq 0 ] && ok "labels with a list marker or in bold" || bad "marked labels" "rc=$rc $out"

echo "Contradictions"
refused "empty" "$(edit 't.replace("- \"always two decimal places\" against \"round them to whole euros\".", "")' | file emptyc)" "## Contradictions: empty"
refused "prose, not a list" "$(edit 't.replace("- \"always", "\"always")' | file prosec)" "## Contradictions: neither None nor a list"

echo "Open points"
refused "a point with no default" "$(edit 't.replace("   Default: a leading minus.", "")' | file nodefault)" "## Open points: point 3 has no default"
refused "a point with an empty default" "$(edit 't.replace("   - **Default:** later.", "   - **Default:**")' | file emptydefault)" "## Open points: point 2 has no default"
refused "a point with no options" "$(edit 't.replace("   Options: (a) two decimal places; (b) whole euros.\n", "")' | file nooptions)" "## Open points: point 1 has no options"
refused "a point with no question" "$(edit 't.replace("3. How does a negative total print?", "3. Options: minus")' | file noquestion)" "## Open points: point 3 has no question"
refused "empty" "$(edit 't.split("## Open points")[0] + "## Open points\n"' | file emptyo)" "## Open points: empty"
refused "a bulleted list, not numbered" "$(edit 't.replace("1. Two", "- Two").replace("2. **A", "- **A").replace("3. How", "- How")' | file bullets)" "## Open points: neither None nor a numbered list"
refused "text before the first point" "$(edit 't.replace("## Open points\n", "## Open points\nThese are open:\n")' | file before)" "## Open points: text before the first point"

echo "sections"
refused "a section missing" "$(edit 't.replace("## Contradictions\n- \"always two decimal places\" against \"round them to whole euros\".\n\n", "")' | file missing)" "## Contradictions: missing"
refused "out of order" "$(edit '"## Contradictions\nNone\n\n" + t.replace("## Contradictions\n- \"always two decimal places\" against \"round them to whole euros\".\n\n", "")' | file order)" "sections out of order"
refused "another section" "$(edit 't + "\n\n## Notes\nx"' | file extra)" "## Notes: not a section of a round"
refused "a section twice" "$(edit 't + "\n\n## Wants\nWhat: x\nWhy: y\nLimits: z"' | file twice)" "## Wants: appears 2 times"
refused "text before the sections" "$(edit '"Round one.\n\n" + t' | file pre)" "text before the first section"
refused "no file" "$WORK/absent.md" "round: no file at"

echo "usage"
for n in 0 -1 x 1.5 ""; do
  run "$g" "$n"
  [ "$rc" -eq 2 ] && ok "round number '$n' is wrong usage" || bad "number '$n'" "rc=$rc $out"
done
run "$g"
[ "$rc" -eq 2 ] && ok "no round number is wrong usage" || bad "no number" "rc=$rc $out"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
