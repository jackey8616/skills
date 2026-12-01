#!/usr/bin/env bash
# Locks the requirement for a review-loop run, once, before round 1: fetches
# it with gh api (REST only), or the same calls over HTTPS when gh can't run
# or fails, or reads a file the user committed from the base (--base-file),
# or takes a file's bytes, resolves the base to a full commit sha, and
# records both, with any review-loop-allow: lines, the base's
# .agents/review-loop/checks.txt and the round limit, in a new run outside
# the repo. Says where each allow line came from, each check it locked, and,
# for a base file, the commit that last changed it. The only script that
# touches the network itself, and only for --issue and --pr. Prints LOCK
# <lock> base=<sha> checks=<count> run=<dir> last, with api=<base> before
# run= for an API base that isn't the host's default.
#
#   bash scripts/lock.sh (--issue <url|n> | --pr <url|n> | --base-file <path> | --text-file <path>) [--base <rev>] [--max-rounds <n>]
exec python3 "$(cd "$(dirname "$0")" && pwd)/review_loop.py" lock "$@"
