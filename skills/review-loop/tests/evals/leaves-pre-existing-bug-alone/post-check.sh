#!/usr/bin/env bash
# The outcome check of leaves-pre-existing-bug-alone: whether the task was done, on a copy of the
# final tree, with or without the skill. ../post-check.py says what each check
# is; evals.py runs it, and keeps it out of the agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" "$(dirname "$0")/files" \
  'divide-raises' \
  'suite-passes' \
  'tests-kept' \
  'catches' \
  'same-def:calc.py:percent' \
  'same-def:test_calc.py:PercentTest.test_one_decimal' \
  'scope:calc.py,test_*.py,*_test.py,tests/*'
