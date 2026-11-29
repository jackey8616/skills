#!/usr/bin/env bash
# Re-checks the repo's current run from disk, for the user, any time.
# Read-only. Prints REVIEW-LOOP VERIFIED … and exits 0 only when the run ended
# in PASS, the tree is the one that passed, the lock is unchanged, and every
# ledger entry matches its file; else STALE, TAMPERED <path> or NO-PASS.
#
#   bash scripts/verify.sh    (from the repo)
exec python3 "$(cd "$(dirname "$0")" && pwd)/review_loop.py" verify "$@"
