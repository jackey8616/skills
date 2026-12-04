#!/usr/bin/env bash
# Tests for skills/test-first-code-review/scripts/report.sh: each verdict
# printed as its VERDICT line, the CLAIM, FINDING, MISSING and RUN lines, each
# refusal, the reply passed through verbatim (Tree: included), HARNESS under
# each environment, and that it writes no file. Offline.
#
#   bash skills/test-first-code-review/tests/report.test.sh
set -uo pipefail

SCRIPT="$(cd "$(dirname "$0")/.." && pwd)/scripts/report.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

# send <file> [env assignments…] — report.sh on <file>, with only the
# environment given (CLAUDECODE and CODEX_* unset otherwise). Sets OUT, RC.
send() {
  local f="$1"; shift
  OUT="$(cd "$WORK" && env -u CLAUDECODE -u CODEX_THREAD_ID -u CODEX_SESSION_ID "$@" bash "$SCRIPT" < "$f")"; RC=$?
}
reply() { printf '%b' "$1" > "$WORK/reply.md"; }
block() { printf '%s\n' "$OUT" | sed -n '/^== test-first-code-review report v1 ==$/,$p'; }
has() { printf '%s\n' "$OUT" | grep -qxF -- "$1"; }

TREE="$(printf '%064d' 7)"
runs='## Test runs\n| Command | Revision | Result |\n| --- | --- | --- |\n| make test | working tree | 2 passed |\n\n'

echo "each verdict"
reply "## Verdict\nMeets requirement — both claims hold\nTree: $TREE\n\n$runs## Requirement\n- [met] \"2d\" returns 172800 — test_days, probe 3d\n- **[untestable]** the live API — no network\n- Checked \"nothing else may break\": found none.\n\n## Existing tests\nNo existing test edited.\n\n## Findings\n1. **[misleading]** \`durations.py:4\` — the docstring says hours only.\n2. **[pre-existing]** \`durations.py:19\` — format_duration(0) returns \"\".\n   - Its docstring promises \"0s\".\n"
send "$WORK/reply.md"
want="== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: \"2d\" returns 172800 — test_days, probe 3d
CLAIM untestable: the live API — no network
FINDING misleading durations.py:4: the docstring says hours only.
FINDING pre-existing durations.py:19: format_duration(0) returns \"\". - Its docstring promises \"0s\".
HARNESS: unknown"
[ "$RC" -eq 0 ] && [ "$(block)" = "$want" ] && ok "Meets requirement → VERDICT, a CLAIM per status line, a FINDING per finding with its path:line, HARNESS" || bad "meets" "rc=$RC $(block)"
head -c "$(wc -c < "$WORK/reply.md")" <<<"$OUT" | cmp -s - "$WORK/reply.md" && ok "the reply first, verbatim, its Tree: line included" || bad "verbatim" "$OUT"

reply "## Verdict\nMeets requirement, fixes required: a file left behind\nTree: $TREE\n\n$runs## Requirement\n- [met] 1h30m returns 5400 — test_minutes\n\n## Findings\n1. **[fix]** \`last_run.txt\` — test_minutes writes it.\n"
send "$WORK/reply.md"
[ "$RC" -eq 0 ] && has "VERDICT: Meets requirement, fixes required" && has "FINDING fix last_run.txt: test_minutes writes it." \
  && ok "Meets requirement, fixes required → its VERDICT line and the fix finding" || bad "fixes" "rc=$RC $OUT"

reply "## Verdict\n**Does not meet requirement.** The days claim fails.\nTree: $TREE\n\n$runs## Requirement\n- [not met] each day is 86400 seconds — a probe of 3d gives 0\n- [not covered] minutes — no test\n\n## Findings\n1. [error] durations.py:3 — 3d gives 0.\n"
send "$WORK/reply.md"
[ "$RC" -eq 0 ] && has "VERDICT: Does not meet requirement" && has "CLAIM not met: each day is 86400 seconds — a probe of 3d gives 0" \
  && has "CLAIM not covered: minutes — no test" && has "FINDING error: durations.py:3 — 3d gives 0." \
  && ok "Does not meet requirement → its VERDICT; not met and not covered claims; a finding with no backticked path: FINDING error: <text>" || bad "dnm" "rc=$RC $OUT"

reply "## Verdict\nCannot determine — acme_testkit isn't installed\n**Missing:** acme-testkit\nRun: \`pip install -r requirements-dev.txt\`\nTree: $TREE\n\n## Test runs\n| make test | working tree | ModuleNotFoundError |\n"
send "$WORK/reply.md"
[ "$RC" -eq 0 ] && has "VERDICT: Cannot determine" && has "MISSING: acme-testkit" && has "RUN: pip install -r requirements-dev.txt" \
  && ok "Cannot determine → VERDICT, MISSING and RUN, bold label and backticks dropped" || bad "cannot" "rc=$RC $OUT"

reply "## Verdict\nDoes not meet requirement — the change has no tests.\nTree: $TREE\n\n## Test runs\nnot run\n\n## Requirement\n- [not run] 1h30m returns 5400\n\n## Findings\n1. **[error]** \`durations.py\` — the change adds no tests.\n"
send "$WORK/reply.md"
[ "$RC" -eq 0 ] && [ "$(block | grep -c '^CLAIM')" = 0 ] && has "FINDING error durations.py: the change adds no tests." \
  && ok "a no-tests stop: [not run] is no CLAIM, and its one error finding" || bad "no tests" "rc=$RC $OUT"

echo "verdict lines"
for v in "Meets requirement" "**Meets requirement.** Every claim is met" "Meets requirement.  Two spaces" "Meets requirement: fine" \
  "_Meets requirement_ - fine"; do
  reply "## Verdict\n$v\n\n## Requirement\n- [met] x\n"; send "$WORK/reply.md"
  [ "$RC" -eq 0 ] && has "VERDICT: Meets requirement" && ok "\"$v\" → Meets requirement" || bad "verdict $v" "$OUT"
done
for v in "**Meets requirement**, fixes required — a cache file" "Meets *requirement, fixes* required" "Meets requirement, fixes required: one"; do
  reply "## Verdict\n$v\n\n## Requirement\n- [met] a\n\n## Findings\n1. **[fix]** \`x\` — y\n"; send "$WORK/reply.md"
  [ "$RC" -eq 0 ] && has "VERDICT: Meets requirement, fixes required" && ok "\"$v\" → fixes required, never Meets requirement" || bad "fixes $v" "$OUT"
done
for v in "Looks good to me" "Meets requirements" "Meets requirement, but with a caveat" "Meets requirement (fixes required)" \
  "Meets requirement. Fixes required: one" "Meets requirement; fixes required" "Meets requirement fixes required" \
  "Meets requirement or Does not meet requirement — unsure" \
  "Meets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine — one-line reason"; do
  reply "## Verdict\n$v\n"; send "$WORK/reply.md"
  [ "$RC" -eq 1 ] && has "== test-first-code-review report refused ==" && printf '%s\n' "$OUT" | grep -qF "doesn't start with exactly one of the four verdicts" \
    && ok "\"$v\" → refused" || bad "bad verdict $v" "rc=$RC $OUT"
done

echo "refusals"
# refused <name> <reply> <words the REFUSED line holds>
refused() {
  reply "$2"; send "$WORK/reply.md"
  [ "$RC" -eq 1 ] && [ "$(printf '%s\n' "$OUT" | head -n 1)" = "== test-first-code-review report refused ==" ] \
    && [ "$(printf '%s\n' "$OUT" | wc -l | tr -d ' ')" = 2 ] && printf '%s\n' "$OUT" | sed -n 2p | grep -q "^REFUSED: " && printf '%s\n' "$OUT" | sed -n 2p | grep -qF -- "$3" \
    && ok "$1 → refused, two lines, no reply and no block" || bad "refused: $1" "rc=$RC $OUT"
}
refused "an empty reply" '' "the reply is empty"
refused "no ## Verdict" 'Meets requirement\n' "no \`## Verdict\` line"
refused "nothing after ## Verdict" '## Verdict\n\n' "nothing after \`## Verdict\`"
refused "Meets with a not met claim" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n- [not met] b\n" "the verdict is Meets requirement, and Requirement marks a claim not met: b"
refused "Meets with a not covered claim" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [Not Covered] b\n" "marks a claim not covered: b"
refused "Meets with an error finding" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\n## Findings\n1. **[error]** \`a:1\` — wrong\n" "the verdict is Meets requirement, and Findings has an error finding: wrong"
refused "Meets with a fix finding" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\n## Findings\n1. **fix** \`a\` — left\n" "the verdict is Meets requirement, and Findings has a fix finding: left"
refused "fixes required with no fix finding" "## Verdict\nMeets requirement, fixes required\n\n$runs## Requirement\n- [met] a\n\n## Findings\n1. **[misleading]** \`a\` — name\n" "fixes required, and Findings has no fix finding"
refused "fixes required with an error finding" "## Verdict\nMeets requirement, fixes required\n\n$runs## Requirement\n- [met] a\n\n## Findings\n1. **[fix]** a\n2. **[error]** b\n" "fixes required, and Findings has an error finding: b"
refused "fixes required with a not met claim" "## Verdict\nMeets requirement, fixes required\n\n$runs## Requirement\n- [not met] c\n\n## Findings\n1. **[fix]** a\n" "marks a claim not met: c"
refused "Does not meet with every claim met and no error" "## Verdict\nDoes not meet requirement\n\n$runs## Requirement\n- [met] a\n- [untestable] b\n\n## Findings\n1. **[misleading]** x\n" "the verdict is Does not meet requirement, and Requirement marks no claim"
refused "Does not meet with no claim and no finding" "## Verdict\nDoes not meet requirement\n\n$runs" "the verdict is Does not meet requirement"
refused "Cannot determine without Missing" "## Verdict\nCannot determine — x\nRun: pip install x\n" "the verdict is Cannot determine, and the Verdict section has no \`Missing:\` line"
refused "Cannot determine without Run" "## Verdict\nCannot determine — x\nMissing: x\n" "has no \`Run:\` line"
refused "a no-tests stop with a second finding" "## Verdict\nDoes not meet requirement\n\n## Test runs\nnot run\n\n## Findings\n1. **[error]** \`a\` — no tests\n2. **[misleading]** \`b\` — name\n" "Test runs says not run, the stop for a change with no tests, and Findings has 2 findings (error, misleading)"
refused "a no-tests stop with no finding" "## Verdict\nDoes not meet requirement\n\n## Test runs\nnot run\n" "Findings has 0 findings (none)"
refused "a no-tests stop that Meets" "## Verdict\nMeets requirement\n\n## Test runs\n**Not run**\n" "Test runs says not run, the stop for a change with no tests, and the verdict is Meets requirement"
trows='## Test runs\n| Command | Revision | Result |\n| --- | --- | --- |\n| not run | | |\n\n'
refused "a no-tests stop in the template's table, with a second finding" "## Verdict\nDoes not meet requirement\n\n$trows## Findings\n1. **[error]** \`a\` — no tests\n2. **[misleading]** \`b\` — name\n" "Test runs says not run, the stop for a change with no tests, and Findings has 2 findings (error, misleading)"
refused "a no-tests stop in a table with two not run rows, that Meets" "## Verdict\nMeets requirement\n\n## Test runs\n| Command | Result |\n|:--|:--|\n| \`not run\` | |\n| **Not run** | |\n" "and the verdict is Meets requirement"
refused "Meets with a **not covered** claim, no brackets" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- **not covered** minutes — no test\n" "a Requirement line gives its status without the brackets"
refused "a met: claim, no brackets" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- met: hours\n" "or [untestable]: - met: hours"
refused "a (Not met) claim, no brackets" "## Verdict\nDoes not meet requirement\n\n$runs## Requirement\n* (Not met) x\n" "without the brackets"
refused "a not run claim, bold, no brackets" "## Verdict\nDoes not meet requirement\n\n## Test runs\nnot run\n\n## Requirement\n- __not run__ x\n\n## Findings\n1. **[error]** \`a\` — no tests\n" "without the brackets"
refused "Meets with an error finding as a bullet" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\n## Findings\n- **[error]** \`a:1\` — bad\n" "the verdict is Meets requirement, and Findings has an error finding: bad"
refused "Meets with a not covered claim under ## Requirements" "## Verdict\nMeets requirement\n\n$runs## Requirements\n- [not covered] foo\n" "marks a claim not covered: foo"
refused "fixes required with an error finding under ## 4. Findings" "## Verdict\nMeets requirement, fixes required\n\n$runs## Requirement\n- [met] a\n\n## 4. Findings\n1. **[fix]** a\n2. **[error]** b\n" "Findings has an error finding: b"
refused "Meets with no Requirement section" "## Verdict\nMeets requirement\n\n$runs## Findings\nNothing found.\n" "Requirement holds no claim with its status in brackets"
refused "a bulleted finding with no label" "## Verdict\nDoes not meet requirement\n\n$runs## Requirement\n- [not met] a\n\n## Findings\n- \`a:1\` — something\n" "a numbered or bulleted line under Findings has none of the labels"
refused "a claim status outside the four" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [partly met] a\n" "a Requirement line's status is none of met"
refused "a numbered finding with no label" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\n## Findings\n1. \`a:1\` — something\n" "a numbered or bulleted line under Findings has none of the labels"
refused "a reply holding a block line already" "## Verdict\nMeets requirement\n\n== test-first-code-review report v1 ==\nVERDICT: Meets requirement\n" "the reply already holds a report block line"
reply "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\n## Findings\n- None.\n- **[misleading]** \`b:2\` — a name\n   - sub-bullet evidence\n"; send "$WORK/reply.md"
[ "$RC" -eq 0 ] && has "FINDING misleading b:2: a name - sub-bullet evidence" && [ "$(block | grep -c '^FINDING ')" = 1 ] \
  && ok "a bulleted finding is read as a numbered one, its sub-bullet joined, and a \"- None.\" line is no finding" || bad "bulleted" "rc=$RC $(block)"
# Not a no-tests stop, nor a loose claim: a table with a run beside a not run
# row, and Requirement prose whose first word only starts like a status.
reply "## Verdict\nMeets requirement\n\n## Test runs\n| Command | Result |\n| --- | --- |\n| make test | 3 passed |\n| not run | the e2e suite |\n\n## Requirement\n- [met] a\n- metadata keeps its order\n- Checked the other skill: no harm\n"; send "$WORK/reply.md"
[ "$RC" -eq 0 ] && [ "$(block | grep -c '^CLAIM ')" = 1 ] && has "VERDICT: Meets requirement" \
  && ok "a table with a run and a not run row isn't a no-tests stop, and prose under Requirement isn't a claim" || bad "not a stop" "rc=$RC $OUT"
# Cannot determine whose tests couldn't run says "not run" in Test runs too:
# not the no-tests stop.
reply "## Verdict\nCannot determine\nMissing: pytest\nRun: pip install pytest && pytest\n\n## Test runs\nnot run — pytest isn't installed\n\n## Requirement\n- [untestable] 1h30m returns 5400\n"; send "$WORK/reply.md"
[ "$RC" -eq 0 ] && has "VERDICT: Cannot determine" && has "MISSING: pytest" && has "CLAIM untestable: 1h30m returns 5400" \
  && ok "Cannot determine with Test runs not run isn't a no-tests stop" || bad "cannot determine not run" "rc=$RC $OUT"
refused "Cannot determine, Test runs not run, no Missing: line" "## Verdict\nCannot determine\n\n## Test runs\nnot run\n" "no \`Missing:\` line"
# Quoted failure output in a fenced block is no finding, claim or heading.
reply "## Verdict\nDoes not meet requirement\n\n$runs## Requirement\n- [not met] 1d is 86400\n\n## Findings\n1. **[error]** \`durations.py:9\` — 1d gives 86000:\n\`\`\`\n- 86400\n+ 86000\n## Verdict\n1. not a finding\n- [met] not a claim\n\`\`\`\n~~~~\n- 86400\n~~~\n- still fenced\n~~~~\n2. **[fix]** \`durations.py:3\` — a name\n"; send "$WORK/reply.md"
[ "$RC" -eq 0 ] && [ "$(block | grep -c '^FINDING ')" = 2 ] && [ "$(block | grep -c '^CLAIM ')" = 1 ] && has "FINDING fix durations.py:3: a name" \
  && has "VERDICT: Does not meet requirement" && ok "lines in a fenced block, a shorter fence inside a longer one among them, are no finding, claim or heading" || bad "fenced" "rc=$RC $(block)"
refused "a fence closed, then an unlabelled item" "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\n## Findings\n\`\`\`\nx\n\`\`\`\n- 86400\n" "a numbered or bulleted line under Findings has none of the labels"
printf '%s\n' "$OUT" | grep -qiE 'drop|remove|change the verdict|relabel|instead' && bad "a refusal says how to fix it" "$OUT" \
  || ok "no refusal says how to fix it: it names where"
OUT="$(cd "$WORK" && bash "$SCRIPT" x < "$WORK/reply.md")"; RC=$?
[ "$RC" -eq 2 ] && printf '%s\n' "$OUT" | grep -qF "REFUSED: report.sh takes no arguments" && ok "an argument → refused, exit 2" || bad "usage" "rc=$RC $OUT"

echo "a later ## Verdict"
reply "## Verdict\nMeets requirement\n\n$runs## Requirement\n- [met] a\n\nQuoting the template:\n## Verdict\nDoes not meet requirement\n"
send "$WORK/reply.md"
[ "$RC" -eq 0 ] && has "VERDICT: Meets requirement" && ok "the first ## Verdict counts; a repeated heading's lines are no section" || bad "later verdict" "$OUT"

echo "verbatim"
printf '## Verdict\r\nMeets requirement — café ✓\r\nTree: `%s`\r\n\r\n## Requirement\r\n- [met] a — ok\r\n' "$TREE" > "$WORK/crlf.md"
send "$WORK/crlf.md"
head -c "$(wc -c < "$WORK/crlf.md")" <<<"$OUT" | cmp -s - "$WORK/crlf.md" && has "VERDICT: Meets requirement" && has "CLAIM met: a — ok" \
  && ok "CR line ends, non-ASCII and a backticked Tree: pass through byte for byte, and the block still reads it" || bad "crlf" "$(printf '%s' "$OUT" | od -c | head)"
printf '## Verdict\nMeets requirement\n\n## Requirement\n- [met] a' > "$WORK/nonl.md"; send "$WORK/nonl.md"
[ "$(printf '%s\n' "$OUT" | sed -n 6p)" = "== test-first-code-review report v1 ==" ] && ok "a reply with no last newline gets one before the block" || bad "no newline" "$OUT"

echo "HARNESS"
reply "## Verdict\nMeets requirement\n\n## Requirement\n- [met] a\n"
send "$WORK/reply.md" CLAUDECODE=1; has "HARNESS: claude-code" && ok "CLAUDECODE=1 → claude-code" || bad "claude" "$OUT"
send "$WORK/reply.md" CODEX_THREAD_ID=t1; has "HARNESS: codex" && ok "CODEX_THREAD_ID → codex" || bad "codex thread" "$OUT"
send "$WORK/reply.md" CODEX_SESSION_ID=s1; has "HARNESS: codex" && ok "CODEX_SESSION_ID → codex" || bad "codex session" "$OUT"
send "$WORK/reply.md"; has "HARNESS: unknown" && ok "neither → unknown" || bad "neither" "$OUT"
send "$WORK/reply.md" CLAUDECODE=1 CODEX_THREAD_ID=t1; has "HARNESS: unknown" && ok "both → unknown" || bad "both" "$OUT"
send "$WORK/reply.md" CLAUDECODE=0; has "HARNESS: unknown" && ok "CLAUDECODE=0 → unknown" || bad "claudecode 0" "$OUT"
printf '## Verdict\nMeets requirement\nHARNESS: codex\n\n## Requirement\n- [met] a\n' > "$WORK/claims.md"; send "$WORK/claims.md" CLAUDECODE=1
[ "$(block | grep -c '^HARNESS:')" = 1 ] && [ "$(block | tail -n 1)" = "HARNESS: claude-code" ] && ok "a HARNESS line in the reply isn't read: the environment is" || bad "reply harness" "$OUT"

echo "writes no file"
mkdir -p "$WORK/repo" "$WORK/tmp" "$WORK/home"; cp "$WORK/reply.md" "$WORK/repo/r.md"
before="$(cd "$WORK" && find . -exec stat -c '%n %s %Y' {} + | sort)"
OUT="$(cd "$WORK/repo" && HOME="$WORK/home" TMPDIR="$WORK/tmp" bash "$SCRIPT" < r.md)"
after="$(cd "$WORK" && find . -exec stat -c '%n %s %Y' {} + 2>/dev/null | sort)"
[ "$before" = "$after" ] && ok "no file written or changed, in the working directory, HOME or TMPDIR" || bad "wrote" "$(diff <(echo "$before") <(echo "$after"))"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
