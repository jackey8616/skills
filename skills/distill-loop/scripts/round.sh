#!/usr/bin/env bash
# Check a round's file and print its count line.
#
#   round.sh <round.md> <n>
#
# round.md holds three `## ` sections, in this order:
#
#   ## Wants            a `What:`, a `Why:` and a `Limits:` line, each with text
#   ## Contradictions   a list, one item a contradiction; or None
#   ## Open points      a numbered list, one item a point: its question on the
#                       item's first line, then an `Options:` line and a
#                       `Default:` line, each with text; or None
#
# A `# ` title before them is allowed, a list marker or bold around a label
# too (`- **Default:** cents`). For a round file in that shape it prints one
# line, and exits 0:
#
#   ROUND <n> of 10 · <k> points open          (`1 point open` for one)
#   ROUND <n> of 10 · past the limit · <k> points open      past ten
#
# Otherwise a line for each thing wrong, naming its section, then
# `ROUND refused`, and exit status 1. Exit status 2 for wrong usage.
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -I "$here/round.py" "$@"
