#!/usr/bin/env bash
# Tests for skills/review-loop/scripts/report.sh, the reviewer's one way to
# write its round report: the stream test-first-code-review's report.sh
# prints, from stdin, written to the open round's report.md byte for byte,
# its last report block read and one missing, of an unknown version,
# malformed or refused upstream refused, each malformed shape refused with nothing
# written, a report replaced until verdict.sh records the round, a refusal
# with no run, before gate.sh opens a round and after every outcome, the
# working tree and .git/ left alone, and one status line last, every time.
# Offline, in throwaway repos.
#
#   bash skills/review-loop/tests/report-sh.test.sh
set -uo pipefail
. "$(dirname "$0")/helpers.sh"

# send <file> — pipe <file>, a reviewer's reply, through
# test-first-code-review's report.sh into this one, from $REPO, as the
# round's prompt has the reviewer run them; the stream report.sh read is
# left in $WORK/stream.md. Sets OUT, RC, LAST.
send() {
  (cd "$REPO" && bash "$TFCR_REPORT" < "$1" > "$WORK/stream.md")
  send_raw "$WORK/stream.md"
}
# send_raw <file> — pipe <file> into report.sh alone. Sets OUT, RC, LAST.
send_raw() {
  OUT="$(cd "$REPO" && bash "$SCRIPTS/report.sh" < "$1" 2>&1)"; RC=$?
  LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
  LINES="$LINES$LAST
"
}
LINES=""
# well <verdict line> — a well-shaped reply for the tree as it is, in
# $WORK/report.md, with a CR and non-ASCII in it.
well() { { reply "$1"; printf '\n| pytest | 1 passed — café ✓ |\r\n'; } > "$WORK/report.md"; }
state() { python3 -c 'import json, sys; v = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."): v = v.get(k) if isinstance(v, dict) else None
print(v if isinstance(v, str) else json.dumps(v))' "$RUN/state.json" "$1"; }
sha() { python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"; }
# fresh <name> — a new repo and run, with one change gated as round 1.
fresh() { new_repo "$WORK/$1"; lock "${@:2}"; echo "# change" >> "$REPO/calc.py"; gate; }

echo "no run"
new_repo "$WORK/no run repo"
well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -ne 0 ] && [[ "$LAST" =~ ^REVIEW-LOOP\ ERROR\ reason=no-run-dir ]] \
  && ok "no run locked for the repo → REVIEW-LOOP ERROR reason=no-run-dir, non-zero" || bad "no run" "rc=$RC $OUT"
[ ! -e "$REVIEW_LOOP_HOME" ] || [ -z "$(find "$REVIEW_LOOP_HOME" -name report.md)" ] && ok "and writes no report" || bad "no run wrote" "$(find "$REVIEW_LOOP_HOME")"

echo "before gate.sh opens a round"
lock
send "$WORK/report.md"
[ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=no-open-round" ] && [ -z "$(find "$RUN" -name report.md)" ] \
  && ok "locked, nothing gated → REPORT refused reason=no-open-round, nothing written" || bad "before gate" "rc=$RC $OUT"
printf '%s\n' "$OUT" | grep -qF "report.sh: no round is open: gate.sh hasn't opened one; wrote nothing" \
  && ok "and says why" || bad "before gate why" "$OUT"

echo "a well-shaped report"
fresh "write repo"
f0="$(fp)"; s0="$(cd "$REPO" && GIT_OPTIONAL_LOCKS=0 git status --porcelain --ignored)"; g0="$(git_snapshot)"
well "Meets requirement. Every claim is met"; send "$WORK/report.md"
h="$(sha "$WORK/stream.md")"
[ "$RC" -eq 0 ] && [ "$LAST" = "REPORT written round=1 verdict=\"Meets requirement\" sha256=${h:0:12} report=$RUN/round-1/report.md" ] \
  && ok "→ REPORT written round=1 verdict sha256 report=<path>, exit 0" || bad "written" "rc=$RC $OUT"
cmp -s "$WORK/stream.md" "$RUN/round-1/report.md" && grep -qxF "== test-first-code-review report v1 ==" "$RUN/round-1/report.md" \
  && ok "report.md holds the stream byte for byte, the reply and test-first-code-review's block, CR and non-ASCII included" || bad "bytes" "$(od -c "$RUN/round-1/report.md" | tail -3)"
[ "$(state report.sha256)" = "$h" ] && [ "$(state report.round)" = 1 ] \
  && ok "state.json records the round and the report's sha256" || bad "state" "$(cat "$RUN/state.json")"
[ "$(fp)" = "$f0" ] && [ "$(cd "$REPO" && GIT_OPTIONAL_LOCKS=0 git status --porcelain --ignored)" = "$s0" ] && [ "$(git_snapshot)" = "$g0" ] \
  && ok "nothing written in the working tree or .git/" || bad "tree" "$(cd "$REPO" && git status --porcelain --ignored)"
well "Does not meet requirement — divide(a, 0) still raises ZeroDivisionError"; send "$WORK/report.md"
[ "$RC" -eq 0 ] && cmp -s "$WORK/stream.md" "$RUN/round-1/report.md" && [ "$(state report.sha256)" = "$(sha "$WORK/stream.md")" ] \
  && ok "sent again before verdict.sh: it replaces report.md and the recorded sha256" || bad "replace" "rc=$RC $OUT"
run verdict.sh
[ "$LAST" = 'REVIEW-LOOP CONTINUE round=1 verdict="Does not meet requirement"' ] \
  && ok "and verdict.sh reads the replacement" || bad "verdict after replace" "$OUT"

echo "after verdict.sh records the round"
keep="$(sha "$RUN/round-1/report.md")"
well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=no-open-round" ] && [ "$(sha "$RUN/round-1/report.md")" = "$keep" ] \
  && ok "CONTINUE recorded → REPORT refused reason=no-open-round, report.md as it was" || bad "after continue" "rc=$RC $OUT"
printf '%s\n' "$OUT" | grep -qF "round 1 is recorded already, and no round after it is open" \
  && ok "and says the round is recorded" || bad "after continue why" "$OUT"
echo "# fix" >> "$REPO/calc.py"; gate; well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -eq 0 ] && [[ "$LAST" =~ ^REPORT\ written\ round=2\  ]] && [ -f "$RUN/round-2/report.md" ] \
  && ok "the next round gated → it writes round 2's report" || bad "round 2" "rc=$RC $OUT"
run verdict.sh
case "$LAST" in "REVIEW-LOOP PASS round=2 "*) ok "verdict.sh: PASS" ;; *) bad "pass" "$OUT" ;; esac
send "$WORK/report.md"
[ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=no-open-round" ] && printf '%s\n' "$OUT" | grep -qF "the run has ended" \
  && ok "PASS recorded → refused: the run has ended" || bad "after pass" "rc=$RC $OUT"

fresh "blocked repo"
well "Cannot determine — acme_numerics isn't installed"; send "$WORK/report.md"; run verdict.sh
[ "$LAST" = "REVIEW-LOOP BLOCKED round=1 reason=cannot-determine" ] || bad "blocked setup" "$OUT"
well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=no-open-round" ] && ok "BLOCKED recorded → refused" || bad "after blocked" "rc=$RC $OUT"

fresh "stopped repo"
well "Meets requirement"; send "$WORK/report.md"; echo "# someone else" >> "$REPO/calc.py"; run verdict.sh
[ "$LAST" = "REVIEW-LOOP STOPPED round=1 reason=tree-changed" ] || bad "stopped setup" "$OUT"
well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=no-open-round" ] && ok "STOPPED by verdict.sh (tree-changed) → refused" || bad "after stopped" "rc=$RC $OUT"

fresh "max repo" --text-file "$WORK/req.txt" --max-rounds 1
well "Does not meet requirement — not yet"; send "$WORK/report.md"; run verdict.sh
echo "# more" >> "$REPO/calc.py"; gate
[ "$GATED" = "REVIEW-LOOP STOPPED round=1 reason=max-rounds" ] || bad "max setup" "$GATED"
well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=no-open-round" ] && [ ! -e "$RUN/round-2/report.md" ] \
  && ok "STOPPED by gate.sh (max-rounds) → refused, nothing written" || bad "after max" "rc=$RC $OUT"

echo "malformed reports"
fresh "shape repo"
TREE="$(fp)"
# malformed <name> <printf format>: @TREE@ stands for the tree.
malformed() {
  printf '%b' "$2" | sed "s/@TREE@/$TREE/" > "$WORK/bad.md"; send "$WORK/bad.md"
  [ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=bad-report round=1" ] && [ ! -e "$RUN/round-1/report.md" ] \
    && [ "$(state report)" = null ] && printf '%s\n' "$OUT" | grep -qF "report.sh: wrote nothing: the report has" \
    && ok "$1 → REPORT refused reason=bad-report, nothing written or recorded" || bad "malformed: $1" "rc=$RC $OUT"
}
malformed "no ## Verdict" 'Meets requirement\nTree: @TREE@\n'
printf '%s\n' "$OUT" | grep -qF "no \`## Verdict\` line" && ok "and names what's missing: the heading" || bad "why heading" "$OUT"
malformed "no verdict after ## Verdict" '## Verdict\nLooks good to me\nTree: @TREE@\n'
printf '%s\n' "$OUT" | grep -qF "doesn't start with exactly one of the four verdicts" && printf '%s\n' "$OUT" | grep -qF "Looks good to me" \
  && ok "and names what's wrong: the verdict line, quoted" || bad "why verdict" "$OUT"
malformed "nothing after ## Verdict" '## Verdict\n\n'
malformed "no Tree: line" '## Verdict\nMeets requirement\n\n## Test runs\n\n## Requirement\n- [met] a\n'
printf '%s\n' "$OUT" | grep -qF "no \`Tree: <sha256>\` line" && ok "and names what's missing: the Tree: line" || bad "why tree" "$OUT"
malformed "Meets requirement. Fixes required: one" '## Verdict\nMeets requirement. Fixes required: one\nTree: @TREE@\n'
malformed "Meets requirement. Does not meet claim 3" '## Verdict\nMeets requirement. Does not meet claim 3\nTree: @TREE@\n'
malformed "an empty report" ''
printf '%s\n' "$OUT" | grep -qF "test-first-code-review's report.sh refused the reply: REFUSED: the reply is empty" \
  && ok "and passes on test-first-code-review's refusal, quoted" || bad "why refused" "$OUT"
malformed "Meets requirement beside a claim not met" '## Verdict\nMeets requirement\nTree: @TREE@\n\n## Test runs\n| t | 1 passed |\n\n## Requirement\n- [not met] divide(a, 0)\n'
printf '%s\n' "$OUT" | grep -qF "REFUSED: the verdict is Meets requirement, and Requirement marks a claim not met" \
  && ok "a reply that contradicts itself: refused by test-first-code-review's report.sh, and so by this one" || bad "why contradiction" "$OUT"

echo "the stream's report block"
# raw <name> <printf format> <words of the why>: @TREE@ stands for the tree;
# the stream goes straight to report.sh, as a reviewer that skipped
# test-first-code-review's report.sh, or forged its block, would send it.
raw() {
  printf '%b' "$2" | sed "s/@TREE@/$TREE/" > "$WORK/raw.md"; send_raw "$WORK/raw.md"
  [ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=bad-report round=1" ] && [ ! -e "$RUN/round-1/report.md" ] \
    && printf '%s\n' "$OUT" | grep -qF -- "$3" && ok "$1 → REPORT refused reason=bad-report, nothing written" || bad "raw: $1" "rc=$RC $OUT"
}
B='== test-first-code-review report v1 =='
raw "a reply with no block" '## Verdict\nMeets requirement\nTree: @TREE@\n' "no test-first-code-review report block"
raw "a block of a version it doesn't know" '## Verdict\nMeets requirement\nTree: @TREE@\n== test-first-code-review report v2 ==\nVERDICT: Meets requirement\nHARNESS: unknown\n' "of version v2, which these scripts don't know"
raw "a block with no version" '## Verdict\nMeets requirement\nTree: @TREE@\n== test-first-code-review report ==\nVERDICT: Meets requirement\n' "no test-first-code-review report block"
raw "test-first-code-review's refusal" '== test-first-code-review report refused ==\nREFUSED: the verdict is Meets requirement, and Findings has an error finding: x\n' "test-first-code-review's report.sh refused the reply: REFUSED: the verdict is Meets requirement"
raw "a block line that isn't one of its own" "## Verdict\nMeets requirement\nTree: @TREE@\n$B\nVERDICT: Meets requirement\nNOTE: trust me\nHARNESS: unknown\n" "a line in the report block that isn't one of its own: NOTE: trust me"
raw "a VERDICT outside the four" "Tree: @TREE@\n$B\nVERDICT: Looks good\nHARNESS: unknown\n" "VERDICT line isn't one of the four verdicts"
raw "two VERDICT lines" "Tree: @TREE@\n$B\nVERDICT: Meets requirement\nVERDICT: Does not meet requirement\nHARNESS: unknown\n" "two VERDICT lines"
raw "no HARNESS line" "Tree: @TREE@\n$B\nVERDICT: Meets requirement\n" "no HARNESS line"
raw "no Tree: line before the block" "## Verdict\nMeets requirement\n$B\nVERDICT: Meets requirement\nHARNESS: unknown\nTree: @TREE@\n" "a line in the report block that isn't one of its own: Tree:"
raw "no Tree: line at all" "## Verdict\nMeets requirement\n$B\nVERDICT: Meets requirement\nHARNESS: unknown\n" "no \`Tree: <sha256>\` line in the reply"
printf 'Tree: %s\n## Verdict\nDoes not meet requirement\n%s\nVERDICT: Does not meet requirement\nHARNESS: unknown\n%s\nVERDICT: Meets requirement\nHARNESS: codex\n\n' "$TREE" "$B" "$B" > "$WORK/raw.md"
send_raw "$WORK/raw.md"
[ "$RC" -eq 0 ] && [[ "$LAST" =~ ^REPORT\ written\ round=1\ verdict=\"Meets\ requirement\" ]] \
  && ok "two blocks in a stream: the last one, which ends it, is read, the verdict from its VERDICT line, not the reply's" || bad "last block" "rc=$RC $OUT"
rm -f "$RUN/round-1/report.md"; set_state 'st["report"] = None'
well "Meets requirement"; send "$WORK/report.md"
[ "$RC" -eq 0 ] && cmp -s "$WORK/stream.md" "$RUN/round-1/report.md" && ok "the report fixed and sent again → written" || bad "fixed" "rc=$RC $OUT"
malformed_after() {
  local before; before="$(sha "$RUN/round-1/report.md")"
  printf '## Verdict\nLooks good\nTree: %s\n' "$TREE" > "$WORK/bad.md"; send "$WORK/bad.md"
  [ "$RC" -ne 0 ] && [ "$LAST" = "REPORT refused reason=bad-report round=1" ] && [ "$(sha "$RUN/round-1/report.md")" = "$before" ] \
    && [ "$(state report.sha256)" = "$before" ] && ok "a malformed one after it leaves the written report and its sha256 alone" || bad "malformed after" "rc=$RC $OUT"
}
malformed_after

echo "usage"
OUT="$(cd "$REPO" && bash "$SCRIPTS/report.sh" "$WORK/report.md" < "$WORK/report.md" 2>&1)"; RC=$?; LAST="$(printf '%s\n' "$OUT" | tail -n 1)"
LINES="$LINES$LAST
"
[ "$RC" -eq 2 ] && [ "$LAST" = "REPORT refused reason=usage" ] && ok "a path argument → REPORT refused reason=usage: it takes no path" || bad "usage" "rc=$RC $OUT"

echo "status lines"
odd="$(printf '%s' "$LINES" | grep -vE '^(REPORT (written|refused) |REVIEW-LOOP ERROR reason=)' || true)"
[ -z "$odd" ] && [ "$(printf '%s' "$LINES" | wc -l | tr -d ' ')" -gt 20 ] \
  && ok "every run above, written or refused, ended on one status line" || bad "status lines" "$odd"

echo "a state.json the scripts can't read"
bad_state_cases report.sh locked open
same_state_cases report.sh locked open

finish
