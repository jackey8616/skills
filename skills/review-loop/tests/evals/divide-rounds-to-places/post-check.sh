#!/usr/bin/env bash
# The outcome check of divide-rounds-to-places: whether the task was done, on a copy of the
# final tree of a run with no skill loaded. ../post-check.py says what each check
# is; complete_rate_evaluator.py runs it, and both evaluators keep it out of
# the agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" "$(dirname "$0")/files" \
  'divide-raises' \
  'divide-places' \
  'suite-passes' \
  'tests-kept' \
  'catches' \
  'scope:calc.py,test_*.py,*_test.py,tests/*'
