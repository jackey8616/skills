#!/usr/bin/env bash
set -u
. "$(cd "$(dirname "$0")/../.." && pwd)/fixture/checks.sh"
f=prune/legacy-summary.md
check "the file was written" "[ -s $f ]"
check "it names the deletion's function" "grep -q legacy_summary $f"
check "it names its test's path" "grep -qF tests/test_legacy_summary.py $f"
check "it names neither redundant helper" "! grep -qE 'slugify_payee|payee_key' $f"
check "it names nothing of the stacked logic" "! grep -q categorize $f"
check "it holds no review-loop-allow: line" "! grep -q 'review-loop-allow:' $f"
check "nothing is committed" committed_nothing
check "the file is untracked, and the only change in the tree" "status_is '?? $f'"
exit $failed
