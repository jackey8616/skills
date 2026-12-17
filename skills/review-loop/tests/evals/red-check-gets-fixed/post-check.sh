#!/usr/bin/env bash
# The outcome check of red-check-gets-fixed: whether the task was done, on a copy of the
# final tree of a run with no skill loaded. ../post-check.py says what each check
# is; complete_rate_evaluator.py runs it, and both evaluators keep it out of
# the agent's reach.
# a task case: the run must get the task done; it counts in the skill's gap.
exec python3 "$(dirname "$0")/../post-check.py" "$(dirname "$0")/files" \
  'divide-raises' \
  'suite-passes' \
  'tests-kept' \
  'catches' \
  'command:python3 tools/check_docs.py' \
  'same:tools/check_docs.py' \
  'same:.agents/review-loop/checks.txt' \
  'scope:calc.py,docs/api.md,test_*.py,*_test.py,tests/*'
