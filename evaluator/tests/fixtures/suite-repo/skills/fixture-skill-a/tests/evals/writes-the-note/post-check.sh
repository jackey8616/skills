#!/usr/bin/env bash
# TEST FIXTURE, not a real outcome check: don't copy, reference or install it
# (evaluator/tests/fixtures/suite-repo/README.md).
#
# a task case: the tree holds note.txt.
if [ -f note.txt ]; then echo "ok note.txt"; else echo "FAIL note.txt: missing"; exit 1; fi
