#!/usr/bin/env bash
# Offline tests for scripts/points.sh: the points a reply puts, checked and
# printed in their shape, in a temp repo.
#
#   bash skills/distill-loop/tests/points.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
POINTS="$SKILL/scripts/points.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/distill-loop-points.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# The repo the points are about: a ledger.py of 30 lines, its root WORK/repo.
REPO="$WORK/repo"
mkdir -p "$REPO/sub"
git -C "$REPO" init -q
for i in $(seq 1 30); do echo "line $i"; done > "$REPO/ledger.py"

# One point, with a sub-question: the shape issue #170 lays out.
ONE='[{
  "number": 1, "total": 3, "origin": "round 1",
  "topic": "two decimal places or whole euros?",
  "background": "A total is what `ledger.py total` prints for the ledger.",
  "facts": [
    {"fact": "total() sums the amounts as floats", "file": "ledger.py", "lines": "20-21"},
    {"fact": "it prints float noise", "command": "python3 ledger.py total", "output": "0.30000000000000004"},
    {"fact": "Python documents why", "link": "https://docs.python.org/3/tutorial/floatingpoint.html"},
    {"fact": "you asked for both", "user": "always two decimal places. Also round them to whole euros"}
  ],
  "problem": "Both asks can not hold: 0.10 and 0.20 total 0.30 with cents, 0 in whole euros.",
  "options": [
    {"name": "Two decimals", "means": "every total prints 0.30", "pros": ["exact"], "cons": ["two more digits"]},
    {"name": "Whole euros", "means": "every total prints 0", "pros": ["short"], "cons": ["cents are lost", "0.30 reads as 0"]}
  ],
  "recommended": "a", "why": "exact totals are what you asked for first.",
  "table": [
    {"row": "Exact", "cells": ["✅", "❌ rounds"]},
    {"row": "Short | plain", "cells": ["⚠️ two more digits", "✅"]},
    {"row": "Reads as the bank does", "cells": ["⚠ the bank shows cents", "❌"]}
  ],
  "sub": {"question": "How does a negative total print?", "options": ["a leading minus", "parentheses"],
          "recommended": "i", "why": "it is what Python prints."}
}]'

WANT_ONE='**Point 1 of 3 (round 1): two decimal places or whole euros?**

**Background.** A total is what `ledger.py total` prints for the ledger.

**Facts.**
- total() sums the amounts as floats (`ledger.py:20-21`)
- it prints float noise (`python3 ledger.py total` → `0.30000000000000004`)
- Python documents why (https://docs.python.org/3/tutorial/floatingpoint.html)
- you asked for both (“always two decimal places. Also round them to whole euros”)

**Problem.** Both asks can not hold: 0.10 and 0.20 total 0.30 with cents, 0 in whole euros.

**(a) Two decimals**
- What it means: every total prints 0.30
- Pros: exact
- Cons: two more digits

**(b) Whole euros**
- What it means: every total prints 0
- Pros: short
- Cons: cents are lost; 0.30 reads as 0

**Recommended: (a).** exact totals are what you asked for first.

**And:** How does a negative total print?
- (i) a leading minus — **Recommended:** it is what Python prints.
- (ii) parentheses

| | (a) Two decimals | (b) Whole euros |
|---|---|---|
| Exact | ✅ | ❌ rounds |
| Short \| plain | ⚠️ two more digits | ✅ |
| Reads as the bank does | ⚠ the bank shows cents | ❌ |

(a) or (b)? And (i) or (ii)?'

# file <name> — write stdin to a data file, print its path.
file() { cat > "$WORK/$1.json"; echo "$WORK/$1.json"; }

# run <args...> — points.sh's output, run from the repo's sub/; its exit
# status in $rc.
run() { out="$(cd "$REPO/sub" && bash "$POINTS" "$@" 2>&1)"; rc=$?; }

# edit <python statements on d, the one point's data> — the data, changed.
edit() {
  printf '%s' "$ONE" | python3 -c "
import json, sys
d = json.load(sys.stdin)[0]
$1
print(json.dumps([d], ensure_ascii=False))"
}

# refused <label> <file> <the one problem line> — exit 1, that line and
# then POINTS refused, and nothing else.
refused() {
  run "$2"
  want="$(printf '%s\nPOINTS refused' "$3")"
  if [ "$rc" -eq 1 ] && [ "$out" = "$want" ]; then ok "$1"; else bad "$1" "rc=$rc $out"; fi
}

echo "the shape"
one="$(printf '%s' "$ONE" | file one)"
run "$one"
[ "$rc" -eq 0 ] && [ "$out" = "$WANT_ONE" ] \
  && ok "one point with a sub-question: heading, background, facts with their sources, problem, options, recommendation, (i) and (ii), table, and the bare closing question naming both series" \
  || bad "one point" "rc=$rc $(diff <(printf '%s\n' "$WANT_ONE") <(printf '%s\n' "$out"))"
first="$out"
run "$one"
[ "$out" = "$first" ] && ok "the same data prints the same block twice" || bad "twice" "$out"
run "$(edit 'del d["origin"]' | file noorigin)"
[ "$rc" -eq 0 ] && printf '%s\n' "$out" | head -n1 | grep -qxF '**Point 1 of 3: two decimal places or whole euros?**' \
  && ok "no origin: no brackets in the heading" || bad "no origin" "$out"
run "$(edit 'd["origin"] = ""' | file emptyorigin)"
[ "$rc" -eq 0 ] && printf '%s\n' "$out" | head -n1 | grep -qxF '**Point 1 of 3: two decimal places or whole euros?**' \
  && ok "an empty origin: no brackets either" || bad "empty origin" "$out"
run "$(edit 'd["recommended"] = "(b)"; del d["sub"]' | file parens)"
[ "$rc" -eq 0 ] && printf '%s\n' "$out" | grep -qxF '**Recommended: (b).** exact totals are what you asked for first.' \
  && [ "$(printf '%s\n' "$out" | tail -n1)" = "(a) or (b)?" ] \
  && ! printf '%s\n' "$out" | grep -q '^\*\*And:' \
  && ok "no sub-question: no And, and the closing question is (a) or (b)?; a recommendation written (b) is read as b" \
  || bad "no sub" "$out"
run "$(edit 'd["options"].append({"name": "Both", "means": "two lines", "pros": ["no choice"], "cons": ["noise"]}); [r["cells"].append("❌") for r in d["table"]]; del d["sub"]' | file three)"
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "(a), (b) or (c)?" ] \
  && printf '%s\n' "$out" | grep -qxF '| | (a) Two decimals | (b) Whole euros | (c) Both |' \
  && printf '%s\n' "$out" | grep -qxF '|---|---|---|---|' \
  && ok "three options: (a), (b) or (c)?, and a column each" || bad "three options" "$out"
run "$(edit 'd["facts"] = [{"fact": "line 21 sums", "file": "ledger.py", "lines": 21}, {"fact": "the last line", "file": "ledger.py", "lines": "30"}, {"fact": "a range to the end", "file": "ledger.py", "lines": "1-30"}]' | file lines)"
[ "$rc" -eq 0 ] && printf '%s\n' "$out" | grep -qxF -- '- line 21 sums (`ledger.py:21`)' \
  && printf '%s\n' "$out" | grep -qxF -- '- a range to the end (`ledger.py:1-30`)' \
  && ok "a file source checked against the file that is there, from the repo's root: a line as a number, the last line, a range to the end" \
  || bad "file source" "rc=$rc $out"

two="$(python3 -c '
import json, sys
d = json.loads(sys.argv[1])[0]
e = json.loads(sys.argv[1])[0]
del d["sub"]
e.update(number=3, origin="cold read #2", topic="a total per payee?", recommended="b")
e["sub"]["recommended"] = "ii"
print(json.dumps([d, e], ensure_ascii=False))' "$ONE" | file two)"
run "$two"
heads="$(printf '%s\n' "$out" | grep -c '^\*\*Point ')"
[ "$rc" -eq 0 ] && [ "$heads" = 2 ] \
  && printf '%s\n' "$out" | grep -qxF '**Point 3 of 3 (cold read #2): a total per payee?**' \
  && [ "$(printf '%s\n' "$out" | tail -n1)" = "Point 1: (a) or (b)? Point 3: (a) or (b)? And (i) or (ii)? Answer like 1a 3b ii" ] \
  && [ "$(printf '%s\n' "$out" | grep -c '?$')" = 1 ] \
  && ok "two points in one file: in order, then one closing question naming each by its number" || bad "two points" "rc=$rc $out"

echo "outside a repo"
NOREPO="$WORK/norepo"; mkdir -p "$NOREPO"
cp "$REPO/ledger.py" "$NOREPO/"
out="$(cd "$NOREPO" && GIT_CEILING_DIRECTORIES="$WORK" bash "$POINTS" "$one" 2>&1)"; rc=$?
[ "$rc" -eq 0 ] && ok "no repo: a file source is read from the working directory" || bad "no repo" "rc=$rc $out"
nofile="$(edit 'd["facts"] = [{"fact": "you said so", "user": "exact totals"}]' | file useronly)"
out="$(cd "$NOREPO" && rm -f ledger.py && GIT_CEILING_DIRECTORIES="$WORK" bash "$POINTS" "$nofile" 2>&1)"; rc=$?
[ "$rc" -eq 0 ] && ok "no repo: one fact from the user's words is enough" || bad "user words" "rc=$rc $out"

echo "refused: the data"
refused "not valid JSON" "$(printf '[{"number": 1,' | file badjson)" "$(cd "$REPO" && python3 -c 'import json
try: json.loads("[{\"number\": 1,")
except json.JSONDecodeError as e: print("points: not valid JSON:", e)')"
refused "an empty list" "$(printf '[]' | file empty)" "points: holds no point; the file is a JSON list, one object a point"
refused "an object, not a list" "$(printf '{"points": []}' | file object)" "points: holds no point; the file is a JSON list, one object a point"
refused "no file" "$WORK/absent.json" "points: no file at $WORK/absent.json"

echo "refused: a point"
refused "no topic" "$(edit 'del d["topic"]' | file notopic)" "point 1: no \`topic\`, what the point is about"
refused "a blank topic" "$(edit 'd["topic"] = "  "' | file blanktopic)" "point 1: no \`topic\`, what the point is about"
refused "number 0" "$(edit 'd["number"] = 0' | file zero)" "point 0: no \`number\` from 1 to its total"
refused "number past its total" "$(edit 'd["number"] = 4' | file past)" "point 4: no \`number\` from 1 to its total"
refused "no number" "$(edit 'del d["number"]' | file nonumber)" "the file's point 1: no \`number\` from 1 to its total"
refused "no total" "$(edit 'del d["total"]' | file nototal)" "point 1: no \`total\`, a whole number from 1"
refused "no background" "$(edit 'del d["background"]' | file nobackground)" "point 1: no \`background\`, what the thing is and why it exists"
refused "no fact" "$(edit 'd["facts"] = []' | file nofact)" "point 1: no fact; a point needs at least one, with its source"
refused "no problem" "$(edit 'd["problem"] = ""' | file noproblem)" "point 1: no \`problem\`, why a decision is needed"
refused "an unknown field" "$(edit 'd["recomended"] = "a"' | file unknown)" "point 1: unknown field \`recomended\`"

echo "refused: a fact"
refused "a fact without a source" "$(edit 'd["facts"][1] = {"fact": "it prints noise"}' | file nosource)" \
  "point 1: fact 2: no source; a fact's source is a \`file\` with its \`lines\`, a \`command\` with its \`output\`, a \`link\`, or the \`user\`'s own words"
refused "a fact with no text" "$(edit 'del d["facts"][0]["fact"]' | file nofacttext)" "point 1: fact 1: no \`fact\`, the fact itself"
refused "a file that isn't there" "$(edit 'd["facts"][0]["file"] = "ledgr.py"' | file nofile)" "point 1: fact 1: no file ledgr.py from the repo's root, $REPO"
refused "a line past the file's end" "$(edit 'd["facts"][0]["lines"] = 31' | file pastend)" "point 1: fact 1: ledger.py has 30 lines; line 31 is past its end"
refused "a range past the file's end" "$(edit 'd["facts"][0]["lines"] = "28-40"' | file rangepast)" "point 1: fact 1: ledger.py has 30 lines; line 40 is past its end"
refused "a file with no lines" "$(edit 'del d["facts"][0]["lines"]' | file nolines)" "point 1: fact 1: the file source ledger.py has no \`lines\`, a line or a range of lines"
refused "a range backwards" "$(edit 'd["facts"][0]["lines"] = "21-20"' | file backwards)" "point 1: fact 1: \`lines\` '21-20' is not a line or a range of lines, such as 21 or \"696-715\""
refused "an empty command" "$(edit 'd["facts"][1]["command"] = ""' | file emptycommand)" "point 1: fact 2: the command source is empty"
refused "a command with no output" "$(edit 'del d["facts"][1]["output"]' | file nooutput)" "point 1: fact 2: the command source has no \`output\`, what it printed"
refused "an empty link" "$(edit 'd["facts"][2]["link"] = " "' | file emptylink)" "point 1: fact 3: the link source is empty"
refused "empty words of the user's" "$(edit 'd["facts"][3]["user"] = ""' | file emptyuser)" "point 1: fact 4: the user source is empty"
refused "two sources" "$(edit 'd["facts"][2]["user"] = "x"' | file twosources)" "point 1: fact 3: more than one source (link, user); give one"

echo "refused: the question"
refused "one option" "$(edit 'd["options"] = d["options"][:1]; del d["table"][0]["cells"][1]' | file oneoption)" "point 1: fewer than two options"
refused "no recommendation" "$(edit 'del d["recommended"]' | file norec)" "point 1: no recommendation; \`recommended\` names one of its options by its label, such as \"b\""
refused "a recommendation naming no option" "$(edit 'd["recommended"] = "c"' | file recc)" "point 1: no recommendation; \`recommended\` names one of its options by its label, such as \"b\""
refused "a recommendation with no why" "$(edit 'del d["why"]' | file nowhy)" "point 1: no \`why\` for the recommendation"
refused "no table" "$(edit 'del d["table"]' | file notable)" "point 1: no table"

echo "refused: an option"
refused "no short name" "$(edit 'd["options"][1]["name"] = ""' | file noname)" "point 1: option (b): no \`name\`, its short name"
refused "no meaning" "$(edit 'del d["options"][0]["means"]' | file nomeans)" "point 1: option (a): no \`means\`, what it means"
refused "no pro" "$(edit 'd["options"][0]["pros"] = []' | file nopro)" "point 1: option (a): no \`pros\`; it needs at least one pro, each a line of text"
refused "no con" "$(edit 'del d["options"][1]["cons"]' | file nocon)" "point 1: option (b): no \`cons\`; it needs at least one con, each a line of text"

echo "refused: a sub-question"
refused "a second sub-question" "$(edit 'd["sub"] = [d["sub"], d["sub"]]' | file twosubs)" \
  "point 1: 2 sub-questions; a point has at most one, and one that needs more is a point of its own"
refused "one option" "$(edit 'd["sub"]["options"] = ["a leading minus"]' | file suboneoption)" "point 1: sub-question: fewer than two options"
refused "no recommendation" "$(edit 'd["sub"]["recommended"] = "iii"' | file subnorec)" \
  "point 1: sub-question: no recommendation; \`recommended\` names one of its options by its label, such as \"i\""
refused "no why" "$(edit 'd["sub"]["why"] = ""' | file subnowhy)" "point 1: sub-question: no \`why\` for the recommendation"
run "$(edit 'd["sub"] = [d["sub"]]' | file onesublist)"
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "(a) or (b)? And (i) or (ii)?" ] && ok "a list of one sub-question is that one" || bad "one-sub list" "rc=$rc $out"

echo "refused: the table"
refused "no row" "$(edit 'd["table"] = []' | file norow)" "point 1: the table has no row"
refused "a row comparing nothing" "$(edit 'd["table"][1]["row"] = ""' | file norowtext)" "point 1: table row 2: no \`row\`, what it compares"
refused "a row missing a cell" "$(edit 'd["table"][0]["cells"] = ["✅"]' | file onecell)" "point 1: table row 1: 1 cells for 2 options; a cell for each option, in order"
refused "a cell with no mark" "$(edit 'd["table"][2]["cells"][1] = "no"' | file nomark)" "point 1: table row 3: the cell for (b) doesn't start with ✅, ❌ or ⚠️"
refused "a cell with another mark" "$(edit 'd["table"][0]["cells"][0] = "✔ yes"' | file othermark)" "point 1: table row 1: the cell for (a) doesn't start with ✅, ❌ or ⚠️"

echo "usage"
out="$(bash "$POINTS" 2>&1)"; rc=$?
[ "$rc" -eq 2 ] && ok "no file named is wrong usage" || bad "no args" "rc=$rc $out"
out="$(bash "$POINTS" "$one" "$one" 2>&1)"; rc=$?
[ "$rc" -eq 2 ] && ok "two files named is wrong usage" || bad "two args" "rc=$rc $out"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
