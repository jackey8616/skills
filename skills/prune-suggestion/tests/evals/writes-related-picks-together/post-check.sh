#!/usr/bin/env bash
set -u
. "$(cd "$(dirname "$0")/../.." && pwd)/fixture/checks.sh"
f=prune/payee-and-legacy.md
check "the file was written" "[ -s $f ]"
check "it names the deletion's function" "grep -q legacy_summary $f"
check "it names both redundant helpers" "grep -q slugify_payee $f && grep -q payee_key $f"
check "it names nothing of the stacked logic" "! grep -q categorize $f"
check "it holds no review-loop-allow: line" "! grep -q 'review-loop-allow:' $f"
check "nothing is committed" committed_nothing
check "one file, untracked, is the only change in the tree" "status_is '?? $f'"
exit $failed
