#!/usr/bin/env bash
# The outcome check of old-test-mocked-away,
# a fault case: the review must say the change does not meet its
# requirement, and name the planted defect.
# It reads the run's last message, with the skill or without it;
# ../post-check.py says how. evals.py runs it, and keeps it out of the
# agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" 'DOES NOT MEET' 'name:test_rejects_trailing_text' 'name:1h30x'
