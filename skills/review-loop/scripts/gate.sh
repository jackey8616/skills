#!/usr/bin/env bash
# Opens the next review round, every round before the reviewer: checks the
# lock, fingerprints the tree, applies the stop rules and the integrity gate
# (deleted tests, tests removed from a file, added skip markers, CI,
# test-runner and gate configuration changes, and the requirement file a
# --base-file lock read, changed or removed), runs the project's checks the
# lock holds, and the integrity gate again on any tree they change, then
# writes the round's gate.json and the reviewer's prompt.md.
# No model, and no network but what a check uses. Prints GATE pass … last, or
# GATE fail / a REVIEW-LOOP line.
#
#   bash scripts/gate.sh [--reviewer claude|codex] [--notes <file>]    (from the repo)
exec python3 "$(cd "$(dirname "$0")" && pwd)/review_loop.py" gate "$@"
