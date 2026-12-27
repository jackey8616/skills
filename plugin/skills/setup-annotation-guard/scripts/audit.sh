#!/usr/bin/env bash
# Section 0's check of a guard already installed, against what a full setup
# would have, without changing anything.
#
#   bash audit.sh SCRATCHPAD
#
# Run from the repo root. Prints, and writes to SCRATCHPAD/audit.txt, either
# `GUARD absent - …` alone, or `GUARD installed <rule files>` and then one
# line per item, `<item> ok|missing - <evidence>`:
#
#   rule <Language>       a rule for each language in git ls-files
#   exception <group>     each directive a configured tool reads, unflagged
#   ignores <glob>        vendored, generated, submodule and captured paths
#   tests                 a rule test for each rule
#   lint                  a lint command with ast-grep test, scan and the ban
#   ci                    CI runs it, found by searching the workflow files
#   AUDIT <n> missing
#
# Exits 0 either way, or 2 if ast-grep or git can't run.
exec python3 "$(cd "$(dirname "$0")" && pwd)/guard.py" audit "$@"
