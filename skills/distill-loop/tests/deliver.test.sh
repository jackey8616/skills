#!/usr/bin/env bash
# Offline tests for scripts/deliver.sh: the block a delivery reply ends with,
# from cold-read's pass.sh output and a document, in a temp directory; and the
# copy of it it writes to .git/distill-loop/delivered.txt in a repo, at the
# path everything-answered's grader 04 reads.
#
#   bash skills/distill-loop/tests/deliver.test.sh
set -uo pipefail

SKILL="$(cd "$(dirname "$0")/.." && pwd)"
DELIVER="$SKILL/scripts/deliver.sh"
PASS="$SKILL/../cold-read/scripts/pass.sh"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/distill-loop-deliver.XXXXXX")"
WORK="$(cd "$WORK" && pwd -P)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

FILLED="$SKILL/tests/fixture/filled.md"
mkdir -p "$WORK/draft" "$WORK/repo/docs" "$WORK/out"
# Every call but the record's runs from $WORK/out, in no repo: git looks no
# higher than $WORK, so none writes into a repo these tests sit in.
export GIT_CEILING_DIRECTORIES="$WORK"
cd "$WORK/out"
DRAFT="$WORK/draft/handover-draft.md"
DOC="$WORK/repo/docs/next-step.md"
cp "$FILLED" "$DRAFT"
cp "$FILLED" "$DOC"

READER='Guesses I would have to make:

1. **Quoting** (To decide): every field, or only those that need it.
2. **Encoding** (Decided): UTF-8 with or without a BOM.

COLD-READ guesses=2'
# The cold read as cold-read saves it beside the draft: pass.sh's output.
READ="$DRAFT.cold-read.txt"
printf '%s' "$READER" | bash "$PASS" "$DRAFT" > "$READ" || { echo "pass.sh failed"; exit 1; }

# run <args...> — deliver.sh's output; its exit status in $rc.
run() { out="$(bash "$DELIVER" "$@" 2>&1)"; rc=$?; }

# refused <label> <what a line starts with> <args...>
refused() {
  local label="$1" first="$2"; shift 2
  run "$@"
  if [ "$rc" -eq 1 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "DELIVER refused" ] \
    && printf '%s\n' "$out" | sed '$d' | awk -v p="$first" 'index($0, p) == 1 { f = 1 } END { exit !f }'; then
    ok "$label"
  else
    bad "$label" "rc=$rc $out"
  fi
}

echo "a file"
run "$DOC" "$READ"
want="> Draft. Whether to quote every field is open.

$(cat "$READ")

To decide:
- Quote every field, or only those that need it. Default: only those that need it.

Where: $DOC"
[ "$rc" -eq 0 ] && [ "$out" = "$want" ] \
  && ok "the status line, the read whole, the points under To decide, and the path, in that order" \
  || bad "the block" "rc=$rc $(diff <(echo "$want") <(echo "$out"))"
printf '%s\n' "$out" | grep -qxF "Cold read of $DRAFT." && printf '%s\n' "$out" | grep -qxF "2. **Encoding** (Decided): UTF-8 with or without a BOM." \
  && ok "the read is pass.sh's output: its document line and the reader's own lines" || bad "the read" "$out"
(cd "$WORK/repo" && bash "$DELIVER" docs/next-step.md "$READ") | tail -n1 | grep -qxF "Where: $DOC" \
  && ok "a relative path is named absolute" || bad "relative" "$out"

echo "an issue"
run "$DRAFT" "$READ" https://github.com/example-ledger-org/ledger/issues/12
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | tail -n1)" = "Where: issue #12, https://github.com/example-ledger-org/ledger/issues/12" ] \
  && ok "Where: the issue's number and link" || bad "issue" "rc=$rc $out"
refused "not an issue URL" "issue: " "$DRAFT" "$READ" https://github.com/example-ledger-org/ledger/pull/12

echo "Ready"
python3 - "$FILLED" "$WORK/ready.md" <<'PY'
import sys
t = open(sys.argv[1]).read()
t = t.replace("> Draft. Whether to quote every field is open.", "> Ready to hand over. Nothing is open.")
t = t.replace("- Quote every field, or only those that need it. Default: only those that need it.", "None")
open(sys.argv[2], "w").write(t)
PY
run "$WORK/ready.md" "$READ"
[ "$rc" -eq 0 ] && [ "$(printf '%s\n' "$out" | head -n1)" = "> Ready to hand over. Nothing is open." ] \
  && printf '%s\n' "$out" | grep -A1 -x 'To decide:' | tail -n1 | grep -qx None \
  && ok "Ready over None: the status line, then To decide: None" || bad "ready" "rc=$rc $out"

echo "no read"
run "$DOC" none
[ "$rc" -eq 0 ] && printf '%s\n' "$out" | sed -n 3p | grep -qxF "The cold read didn't happen: no read came back." \
  && ! printf '%s\n' "$out" | grep -q 'COLD-READ' && ok "none: says the read didn't happen, in its place" || bad "none" "rc=$rc $out"
refused "none, and Ready to hand over" "read: none, and the status line is Ready" "$WORK/ready.md" none

echo "refused"
printf '1. x\nCOLD-READ guesses=1\n' > "$WORK/bare.txt"
refused "a read that isn't pass.sh's output: no document line" "read: its first line" "$DOC" "$WORK/bare.txt"
sed '$d' "$READ" > "$WORK/cut.txt"
refused "a read cut short: no count line" "read: its last line" "$DOC" "$WORK/cut.txt"
printf 'Cold read of %s.\n\nCOLD-READ unavailable reason=no-read\n' "$DRAFT" > "$WORK/unavailable.txt"
refused "an unavailable line in place of a count" "read: its last line" "$DOC" "$WORK/unavailable.txt"
sed 's/with or without a BOM/with a BOM or none/' "$READ" > "$WORK/edited.txt"
refused "a read changed after pass.sh printed it: an item reworded" "read: it doesn't match its fingerprint" "$DOC" "$WORK/edited.txt"
sed '/^1\. /d' "$READ" > "$WORK/dropped.txt"
refused "a read changed after pass.sh printed it: an item dropped" "read: it doesn't match its fingerprint" "$DOC" "$WORK/dropped.txt"
sed 's/^COLD-READ guesses=.*/COLD-READ guesses=9/' "$READ" > "$WORK/recounted.txt"
refused "a read changed after pass.sh printed it: another count" "read: it doesn't match its fingerprint" "$DOC" "$WORK/recounted.txt"
for ch in $'\r' $'\x0c' $'\x1e' $'\xe2\x80\xa8' $'\xc2\x85'; do
  printf '%s' "${READER/every field/every${ch}field}" | bash "$PASS" "$DRAFT" > "$WORK/odd.txt"
  out="$(bash "$DELIVER" "$DOC" "$WORK/odd.txt" 2>&1)" && printf '%s\n' "$out" | grep -qF "every${ch}field" \
    && ok "a reader's item holding $(printf '%s' "$ch" | od -An -tx1 | tr -d ' '), passed on unchanged, is delivered" \
    || bad "an item holding $(printf '%s' "$ch" | od -An -tx1 | tr -d ' ')" "$out"
done
sed 2d "$READ" > "$WORK/unprinted.txt"
refused "a read with no fingerprint line" "read: its second line" "$DOC" "$WORK/unprinted.txt"
python3 -c 'import sys; t=open(sys.argv[1]).read(); open(sys.argv[2],"w").write(t.replace("## Constraints\nStandard library only.\n\n", ""))' "$FILLED" "$WORK/bad.md"
refused "a document check.sh fails" "check.sh: ## Constraints: missing" "$WORK/bad.md" "$READ"
python3 -c 'import sys; t=open(sys.argv[1]).read(); open(sys.argv[2],"w").write(t.replace("Standard library only.", "Standard library only.\n\n/goal implement docs/next-step.md"))' "$FILLED" "$WORK/goal.md"
refused "a document with a /goal line" "document: a /goal line" "$WORK/goal.md" "$READ"
for line in '- /goal do it' '> /goal do it' '`/goal do it`' '  * /goal do it'; do
  python3 -c 'import sys; t=open(sys.argv[1]).read(); open(sys.argv[2],"w").write(t.replace("## Pointers\n", "## Pointers\n" + sys.argv[3] + "\n", 1))' "$FILLED" "$WORK/goal2.md" "$line"
  refused "a /goal line behind a marker: $line" "document: a /goal line" "$WORK/goal2.md" "$READ"
done

echo "usage"
run "$WORK/absent.md" "$READ"
[ "$rc" -eq 2 ] && ok "no document is wrong usage" || bad "no document" "rc=$rc $out"
run "$DOC"
[ "$rc" -eq 2 ] && ok "no read argument is wrong usage" || bad "no read" "rc=$rc $out"
run "$DOC" "$WORK/absent.txt"
[ "$rc" -eq 2 ] && ok "no file at the read's path is wrong usage" || bad "no read file" "rc=$rc $out"

echo "outside a repo, writes no file"
inventory() {
  python3 - "$WORK" <<'INVENTORY'
import json, os, sys
from pathlib import Path
root = Path(sys.argv[1])
print(json.dumps([(str(p.relative_to(root)), p.stat().st_size, p.stat().st_mtime_ns)
                  for p in sorted(root.rglob('*'))]))
INVENTORY
}
before="$(inventory)"
run "$DOC" "$READ"; run "$WORK/goal.md" "$READ"
[ "$(inventory)" = "$before" ] && ok "nothing written or changed" || bad "files" "changed"

echo "in a repo, the record of what it printed"
# The path everything-answered's grader 04 reads, from its focus.
G04="$SKILL/tests/evals/everything-answered/graders/04-ready-unless-the-read-raised-one.md"
REL="$(sed -n 's/^focus: *{ *source: *file, *path: *\([^ }]*\) *}.*/\1/p' "$G04")"
[ "$REL" = ".git/distill-loop/delivered.txt" ] && ok "grader 04's focus is the file .git/distill-loop/delivered.txt" || bad "04's focus" "$REL"
git -C "$WORK/repo" init -q
REC="$WORK/repo/$REL"
# deliver <args...> — run from the repo's top, stdout to $WORK/stdout; rc in $rc.
deliver() { (cd "$WORK/repo" && bash "$DELIVER" "$@" > "$WORK/stdout" 2> "$WORK/stderr"); rc=$?; }
deliver "$DOC" "$READ"
[ "$rc" -eq 0 ] && [ -s "$WORK/stdout" ] && cmp -s "$WORK/stdout" "$REC" \
  && ok "a file: the record holds what it printed, byte for byte" || bad "the record" "rc=$rc $(cmp "$WORK/stdout" "$REC" 2>&1)"
[ "$(git -C "$WORK/repo" status --porcelain --untracked-files=all)" = "?? docs/next-step.md" ] \
  && ok "nothing in the working tree but the document" || bad "the tree" "$(git -C "$WORK/repo" status --porcelain --untracked-files=all)"
deliver "$DRAFT" "$READ" https://github.com/example-ledger-org/ledger/issues/12
[ "$rc" -eq 0 ] && cmp -s "$WORK/stdout" "$REC" && tail -n1 "$REC" | grep -qxF "Where: issue #12, https://github.com/example-ledger-org/ledger/issues/12" \
  && ok "an issue, a second call: the record replaced by what it printed" || bad "the record replaced" "rc=$rc $(cat "$REC")"
deliver "$DOC" none
[ "$rc" -eq 0 ] && cmp -s "$WORK/stdout" "$REC" && grep -qxF "The cold read didn't happen: no read came back." "$REC" \
  && ok "none: the record holds the block with no read" || bad "the record, none" "rc=$rc $(cat "$REC")"
(cd "$WORK/repo/docs" && bash "$DELIVER" next-step.md "$READ" > "$WORK/stdout")
cmp -s "$WORK/stdout" "$REC" && ok "from a subdirectory: the record at the repo's .git/" || bad "subdirectory" "$(ls "$WORK/repo/docs")"
deliver "$WORK/absent.md" "$READ"
[ "$rc" -eq 2 ] && cmp -s "$WORK/stdout" /dev/null && [ -f "$REC" ] && ok "wrong usage leaves the record alone" || bad "usage" "rc=$rc"
deliver "$WORK/bad.md" "$READ"
[ "$rc" -eq 1 ] && [ ! -e "$REC" ] && ok "a refusal removes the record of an earlier call" || bad "refusal" "rc=$rc $(ls "$WORK/repo/.git/distill-loop")"
deliver "$WORK/bad.md" "$READ"
[ "$rc" -eq 1 ] && [ ! -e "$REC" ] && ok "a refusal with no record writes none" || bad "refusal again" "rc=$rc"
deliver "$DOC" "$READ"
cp "$WORK/stdout" "$WORK/expected"
rm -rf "$WORK/repo/.git/distill-loop" && printf 'x' > "$WORK/repo/.git/distill-loop"
deliver "$DOC" "$READ"
[ "$rc" -eq 0 ] && cmp -s "$WORK/stdout" "$WORK/expected" && grep -q "not written" "$WORK/stderr" \
  && ok "a record it can't write: said on stderr, the block and exit status unchanged" || bad "unwritable" "rc=$rc $(cat "$WORK/stderr")"
rm -f "$WORK/repo/.git/distill-loop"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
