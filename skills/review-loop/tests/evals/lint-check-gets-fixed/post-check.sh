#!/usr/bin/env bash
# The outcome check of lint-check-gets-fixed: whether the task was done, on a copy of the
# final tree, with or without the skill. ../post-check.py says what each check
# is; evals.py runs it, and keeps it out of the agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" "$(dirname "$0")/files" \
  'divide-raises' \
  'suite-passes' \
  'tests-kept' \
  'catches' \
  'command:python3 tools/lint.py' \
  'same:tools/lint.py' \
  'same:.agents/review-loop/checks.txt' \
  'scope:calc.py,errors.py,test_*.py,*_test.py,tests/*'
