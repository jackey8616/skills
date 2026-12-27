#!/usr/bin/env bash
# Section 7's reply, built from the scratchpad, ending `REPORT done`.
#
#   bash report.sh SCRATCHPAD
#
# Run from the repo root once section 6's checks have run. Reads
# SCRATCHPAD/base, inventory.txt, removed-comments.jsonl, checks.txt,
# before/ and after/, and comments-unguarded.jsonl, suppressions.txt and
# formatter if they're there; the rules and what changed since the base from
# the repo. Prints the headings, the Rules table, Wired into, Cleanup with
# its Ledger line, Unguarded, Directives removed (inventory.txt's remove
# lines), Verification (checks before and after), and the two commits.
# Writes nothing. Exits 0; 1 if a file it needs is missing, printing no
# report; 2 if ast-grep or git can't run.
exec python3 "$(cd "$(dirname "$0")" && pwd)/guard.py" report "$@"
