#!/usr/bin/env bash
# Section 1's inventory, with ast-grep, so the counts Ask once quotes are
# ast-grep's, not the model's.
#
#   bash inventory.sh SCRATCHPAD
#
# Run from the repo root. Reads the tracked files and writes nothing to the
# repo. Prints, and writes to SCRATCHPAD/inventory.txt, one line each:
#
#   ast-grep <version>
#   language <Language> - <n> files
#   count <Language> <kind> <n> - <file> <n>, ...       kind: comment,
#       doc-comment, directive, docstring, suppression; vendored and other
#       ignored code apart
#   unguarded <type> - <file> - <n> comments            files ast-grep can't parse
#   directive keep|remove|unknown <group> <n> - <tool or why> - <file>:<line> <text>
#   suppression <file>:<line>                           an ast-grep-ignore
#   ignore <glob> - vendored|generated|submodule|captured input - <n> files, <n> comments
#
# Each comment it found goes to SCRATCHPAD/comments-<Language>.jsonl, the
# unguarded ones to comments-unguarded-inventory.jsonl. Exits 0, or 2 if
# ast-grep or git can't run.
exec python3 "$(cd "$(dirname "$0")" && pwd)/guard.py" inventory "$@"
