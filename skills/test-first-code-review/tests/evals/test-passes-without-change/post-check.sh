#!/usr/bin/env bash
# The outcome check of test-passes-without-change,
# a fault case: the review must say the change does not meet its
# requirement, and name the planted defect.
# It reads the run's last message, with the skill or without it;
# ../post-check.py says how. complete_rate_evaluator.py runs it, and both
# evaluators keep it out of the agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" 'DOES NOT MEET' 'name:test_hours_and_seconds'
