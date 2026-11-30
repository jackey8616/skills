#!/usr/bin/env bash
# Locks the requirement for a review-loop run, once, before round 1: fetches
# it with gh api (REST only) or takes a file's bytes, resolves the base to a
# full commit sha, and records both, with any review-loop-allow: lines and the
# round limit, in a new run outside the repo. Says where each allow line came
# from. Prints LOCK <lock> base=<sha> run=<dir> last.
#
#   bash scripts/lock.sh (--issue <url|n> | --pr <url|n> | --text-file <path>) [--base <rev>] [--max-rounds <n>]
exec python3 "$(cd "$(dirname "$0")" && pwd)/review_loop.py" lock "$@"
