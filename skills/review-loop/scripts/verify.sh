#!/usr/bin/env bash
# Re-checks the repo's current run from disk, for the user, any time.
# Read-only. Prints REVIEW-LOOP VERIFIED … and exits 0 only when the run ended
# in PASS, the tree is the one that passed, the lock is unchanged, and every
# ledger entry matches its file; else STALE, TAMPERED <path> or NO-PASS.
#
# --report prints the run's record first, from its files, with no model in
# the path: the outcome, the requirement and where it came from, the base
# and the trees, the scripts, each round, everything the gate let through,
# what it flagged for the reviewer, the checks, what the record can't vouch
# for, the changed files, and the gate.sh --check command that re-checks the
# change. Each section under a fixed heading, `none` when it has nothing to
# say. Its last line, and its exit status, are verify.sh's own. With no run
# for the repo: REVIEW-LOOP NO-PASS state=no-run.
#
#   bash scripts/verify.sh [--report]    (from the repo)
exec python3 "$(cd "$(dirname "$0")" && pwd)/review_loop.py" verify "$@"
