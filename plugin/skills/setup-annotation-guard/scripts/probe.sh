#!/usr/bin/env bash
# Section 6's bypass probe, run through the repo's lint target.
#
#   bash probe.sh SCRATCHPAD
#
# Run from the repo root once the lint target is wired and SCRATCHPAD/checks.txt
# names it on its `lint:` line. Writes annotation-guard-probe.<ext> at the repo
# root, <ext> the language of the first guard rule file by name, holding an
# ast-grep-ignore comment, a blank line and another comment, and runs the lint
# command: it must fail with git grep printing the file's first line. Then it
# drops that line and runs it again: it must fail with the scan reporting the
# other comment. The file is deleted however it ends. Each run's output goes
# to SCRATCHPAD/probe/ignore.log and scan.log. Prints, and saves to
# SCRATCHPAD/probe.txt:
#   PROBE ignore caught|missed - <evidence>
#   PROBE scan caught|missed - <evidence>
#   PROBE done - <file> deleted
# Exits 0 once both runs are done, caught or missed; 1 with no lint command,
# no rule file, a language with no probe, or the probe file already there,
# running nothing; 2 if ast-grep or git can't run.
exec python3 "$(cd "$(dirname "$0")" && pwd)/guard.py" probe "$@"
