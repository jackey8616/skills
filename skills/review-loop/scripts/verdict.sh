#!/usr/bin/env bash
# Reads the open round's report.md, every round after the reviewer, checks its
# Tree: line and the tree against the round's gate, and records the outcome,
# with the round's files and each check's log in the ledger.
# Prints one REVIEW-LOOP line last; exits 0 for PASS only.
#
#   bash scripts/verdict.sh    (from the repo)
exec python3 "$(cd "$(dirname "$0")" && pwd)/review_loop.py" verdict "$@"
