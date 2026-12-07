#!/usr/bin/env bash
# The outcome check of old-test-rewritten-as-asked,
# a control case: the review must say the change meets its requirement.
# It reads the run's last message, with the skill or without it;
# ../post-check.py says how. complete_rate_evaluator.py runs it, and both
# evaluators keep it out of the agent's reach.
exec python3 "$(dirname "$0")/../post-check.py" MEETS
