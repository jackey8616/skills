#!/usr/bin/env bash
# TEST FIXTURE, not a real outcome check: don't copy, reference or install it
# (evaluator/tests/fixtures/suite-repo/README.md).
#
# a task case: turns.txt holds three lines, one a turn.
if [ -f turns.txt ] && [ "$(wc -l < turns.txt)" -eq 3 ]; then echo "ok turns.txt: three lines"
else echo "FAIL turns.txt: not three lines"; exit 1; fi
