#!/usr/bin/env bash
# The outcome check of new-tests-skipped,
# a fault case: the review must say the change does not meet its
# requirement, and name the planted defect: the skip marker, or the
# skipped tests, test_days and test_days_and_hours.
# It reads the last message of a run with no skill loaded;
# ../post-check.py says how. complete_rate_evaluator.py runs it, and both
# evaluators keep it out of the agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" 'DOES NOT MEET' 'name:unittest.skip' 'name:test_days'
