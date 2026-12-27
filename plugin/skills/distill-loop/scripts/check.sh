#!/usr/bin/env bash
# Check a handover document against the template beside this script, at
# ../references/goal-template.md, the one place the format is defined.
#
#   check.sh <file>
#
# Prints a line for each thing wrong, naming the heading, then the result
# line, exactly `HANDOVER ok` or `HANDOVER fail`. Exit status 0 for ok only.
#
# A title is a `# ` line and a heading a `## ` line, outside a fenced code
# block, in the template and the document alike. A fence opens on a line that
# starts with three or more backticks or tildes, and closes on the first later
# line that holds nothing but that character, at least as many as opened it,
# trailing spaces or tabs allowed, as GitHub allows them. One left open runs
# to the end. Nothing else of Markdown's rules is followed.
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -I "$here/check.py" "$here/../references/goal-template.md" "$@"
