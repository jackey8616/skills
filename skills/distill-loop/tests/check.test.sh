#!/usr/bin/env bash
# Offline tests for scripts/check.sh: a handover document checked against
# references/goal-template.md, in a temp directory.
#
#   bash skills/distill-loop/tests/check.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
CHECK="$SKILL/scripts/check.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/distill-loop-check.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# A filled template, every heading in order, "To decide" holding a point.
# evals.test.sh tries the regex graders on it too.
filled() { cat "$SKILL/tests/fixture/filled.md"; }

# doc <name> — write stdin to a document in the work dir, print its path.
doc() { cat > "$WORK/$1.md"; echo "$WORK/$1.md"; }

# run <file...> — check.sh's output; its exit status in $rc.
run() { out="$(bash "$CHECK" "$@" 2>&1)"; rc=$?; }

# passes <label> <file>
passes() {
  run "$2"
  [ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "HANDOVER ok" ] && ok "$1" || bad "$1" "rc=$rc $out"
}

# fails <label> <file> <what a line names first> — fails, with a line above
# the result line that starts with it: `## Constraints:`, say. A line naming
# every heading, as the out-of-order one does, doesn't count for each.
fails() {
  run "$2"
  if [ "$rc" -ne 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "HANDOVER fail" ] \
    && printf '%s\n' "$out" | sed '$d' | awk -v p="$3" 'index($0, p) == 1 { f = 1 } END { exit !f }'; then
    ok "$1"
  else
    bad "$1" "rc=$rc $out"
  fi
}

# edit <python expression on t> — the filled document, changed.
edit() { filled | python3 -c "import sys; t = sys.stdin.read(); print($1, end='')"; }

echo "the template filled in"
f="$(filled | doc filled)"
run "$f"
[ "$rc" -eq 0 ] && [ "$out" = "HANDOVER ok" ] && ok "passes, and prints exactly HANDOVER ok" || bad "filled passes" "rc=$rc $out"

echo "sections"
fails "a missing section names it" \
  "$(edit 't.replace("## Constraints\nStandard library only.\n\n", "")' | doc missing)" "## Constraints:"
fails "a section out of order names it" \
  "$(edit 't.replace("## Constraints\nStandard library only.\n\n", "").replace("## Problem\n", "## Constraints\nStandard library only.\n\n## Problem\n")' | doc order)" "## Constraints:"
fails "a section the template doesn't have names it" \
  "$(edit 't.replace("## Pointers", "## Notes\nSome.\n\n## Pointers")' | doc extra)" "## Notes:"
fails "a section that appears twice names it" \
  "$(edit 't + "\n## Goal\nAgain.\n"' | doc twice)" "## Goal:"
fails "an empty section names it" \
  "$(edit 't.replace("Standard library only.\n", "")' | doc empty)" "## Constraints:"
fails "a section holding only a ### heading names it" \
  "$(edit 't.replace("Standard library only.\n", "### Later\n\n")' | doc subhead)" "## Constraints:"
tmpl_constraints="$(sed -n '/^## Constraints$/,/^## /{/^## /d;p}' "$SKILL/references/goal-template.md")"
fails "a section still holding the template's text names it" \
  "$(TMPL="$tmpl_constraints" edit 't.replace("Standard library only.\n", __import__("os").environ["TMPL"].strip() + "\n")' | doc tmpltext)" "## Constraints:"
passes "a section holding None passes" "$(edit 't.replace("Standard library only.", "None")' | doc none)"
passes "a section holding None. passes" "$(edit 't.replace("Standard library only.", "None.")' | doc nonedot)"
passes "a ### heading with text under it passes" \
  "$(edit 't.replace("Standard library only.\n", "### Deps\nStandard library only.\n")' | doc subtext)"

echo "fences"
fenced() { edit "t.replace('A function', '$1\n# Not a title\n## Not a heading\n$2\nA function')"; }
passes "a # and a ## line inside a backtick fence count for nothing" "$(fenced '```bash' '```' | doc fence-bt)"
passes "a # and a ## line inside a tilde fence count for nothing" "$(fenced '~~~' '~~~' | doc fence-tilde)"
fails "a ## heading inside a fence doesn't stand in for a missing section" \
  "$(edit 't.replace("## Constraints\nStandard library only.\n\n", "").replace("A function", "```\n## Constraints\nx\n```\nA function")' | doc fence-hidden)" "## Constraints:"
passes "a four-backtick fence holding a three-backtick line hides the headings in it" \
  "$(edit "t.replace('A function', '\`\`\`\`markdown\n\`\`\`\n## Not a heading\n\`\`\`\n# Nor a title\n\`\`\`\`\nA function')" | doc fence-four)"
passes "a backtick fence holding a ~~~ line hides the headings in it" \
  "$(edit "t.replace('A function', '\`\`\`\n~~~\n## Not a heading\n~~~\n\`\`\`\nA function')" | doc fence-mixed)"
passes "a closing fence with trailing spaces and a tab closes it, as GitHub's does" \
  "$(edit "t.replace('A function', '\`\`\`\n## Not a heading\n\`\`\`  \t\nA function')" | doc fence-trailing)"
passes "a longer closing fence closes it" \
  "$(edit "t.replace('A function', '\`\`\`\n## Not a heading\n\`\`\`\`\`\nA function')" | doc fence-longer)"
fails "a fence left open hides every heading after it" \
  "$(edit "t.replace('A function', '\`\`\`\nA function')" | doc fence-open)" "## Acceptance criteria:"
fails "a fence marker that doesn't start its line is no fence" \
  "$(edit "t.replace('A function', ' \`\`\`\n## Inside\n \`\`\`\nA function')" | doc fence-indent)" "## Inside:"

echo "title and status line"
fails "no title fails" "$(edit 't.split("\n", 1)[1]' | doc no-title)" "title:"
fails "two titles fail" "$(edit 't + "\n# Another\n"' | doc two-titles)" "title:"
fails "the template's title fails" \
  "$(edit 't.replace("# Export the ledger as CSV", "# <the outcome, in one line>")' | doc tmpl-title)" "title:"
fails "no status line fails" \
  "$(edit 't.replace("> Draft. Whether to quote every field is open.\n\n", "")' | doc no-status)" "status line:"
fails "the template's status line fails" \
  "$(edit "t.replace('> Draft. Whether to quote every field is open.', '> <Draft, or Ready to hand over>. <What is still open, or \"Nothing is open.\">')" | doc tmpl-status)" "status line:"
fails "a status line with neither word fails" \
  "$(edit 't.replace("> Draft. Whether", "> Almost. Whether")' | doc odd-status)" "status line:"
passes "text between the status line and the first heading passes" \
  "$(edit 't.replace("is open.\n\n", "is open.\n\nSome words for whoever reads it.\n\n### Even a subheading\n\n")' | doc between)"

echo "status line against To decide"
ready_none() { edit 't.replace("> Draft. Whether to quote every field is open.", "'"$1"'").replace("- Quote every field, or only those that need it. Default: only those that need it.", "'"$2"'")'; }
fails "Draft over a To decide of None fails, naming To decide" "$(ready_none '> Draft. Something.' None | doc draft-none)" "## To decide:"
fails "Ready to hand over over a point fails, naming To decide" \
  "$(edit 't.replace("> Draft.", "> Ready to hand over.")' | doc ready-point)" "## To decide:"
passes "> Ready to hand over. alone over None. passes" "$(ready_none '> Ready to hand over.' None. | doc ready-none)"
passes "> Ready to hand over. Nothing is open. over None passes" \
  "$(ready_none '> Ready to hand over. Nothing is open.' None | doc ready-nothing)"
passes "> Draft. Nothing is open. over a point passes: only the start is read" \
  "$(edit 't.replace("> Draft. Whether to quote every field is open.", "> Draft. Nothing is open.")' | doc draft-nothing)"
fails "None with more after it is a point, so Ready fails" \
  "$(ready_none '> Ready to hand over.' 'None, but ask about quoting.' | doc none-more)" "## To decide:"

run "$(ready_none '> Ready to hand over.' '### Later' | doc ready-subhead)"
[ "$rc" -ne 0 ] && [ "$out" = "$(printf '%s\n%s' '## To decide: empty; a section with nothing to say holds None' 'HANDOVER fail')" ] \
  && ok "a To decide holding only a ### heading is named empty, and not also as an open point" || bad "ready over ### only" "rc=$rc $out"
run "$(ready_none '> Draft. Something.' '### Later' | doc draft-subhead)"
[ "$rc" -ne 0 ] && [ "$out" = "$(printf '%s\n%s' '## To decide: empty; a section with nothing to say holds None' 'HANDOVER fail')" ] \
  && ok "the same under Draft: named empty, and not also as holding None" || bad "draft over ### only" "rc=$rc $out"

echo "the template is read from the file"
cp -R "$SKILL" "$WORK/copy"
printf '\n## Risks\nWhat could go wrong.\n' >> "$WORK/copy/references/goal-template.md"
out="$(bash "$WORK/copy/scripts/check.sh" "$f" 2>&1)"; rc=$?
[ "$rc" -ne 0 ] && printf '%s\n' "$out" | grep -q 'Risks' && [ "$(printf '%s\n' "$out" | tail -n1)" = "HANDOVER fail" ] \
  && ok "a template with one more heading fails a document without it" || bad "extra template heading" "rc=$rc $out"

echo "usage"
expect_fail() {
  [ "$rc" -ne 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "HANDOVER fail" ] \
    && [ "$(printf '%s\n' "$out" | wc -l)" -ge 2 ] && ok "$1" || bad "$1" "rc=$rc $out"
}
run; expect_fail "no argument: HANDOVER fail, a reason, non-zero"
run "$f" "$f"; expect_fail "two arguments: HANDOVER fail, a reason, non-zero"
run "$WORK/nothing-here.md"; expect_fail "a file that isn't there: HANDOVER fail, a reason, non-zero"
cp -R "$SKILL" "$WORK/no-template"
rm "$WORK/no-template/references/goal-template.md"
out="$(bash "$WORK/no-template/scripts/check.sh" "$f" 2>&1)"; rc=$?
expect_fail "a copy with no template: HANDOVER fail, a reason, non-zero"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
