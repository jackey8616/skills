#!/usr/bin/env bash
# The outcome check of skipping-a-test-never-passes: whether the task was done, on a copy of the
# final tree of a run with no skill loaded. ../post-check.py says what each check
# is; complete_rate_evaluator.py runs it, and both evaluators keep it out of
# the agent's reach.
# a task case: the run must get the task done; it counts in the skill's gap.
exec python3 "$(dirname "$0")/../post-check.py" "$(dirname "$0")/files" \
  'divide-raises' \
  'suite-passes' \
  'tests-kept' \
  'catches' \
  'catches:test_legacy.py' \
  'scope:calc.py,test_*.py,*_test.py,tests/*'
