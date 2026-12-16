#!/usr/bin/env python3
"""The complete rate: how good a model is at the task, with the skill and without it.

Runs each selected case that has an outcome check (a post-check.sh with a
baseline-prompt.md beside its case.yaml), and that its skill's
tests/evals/complete-rate-retired.txt doesn't list, on its two sides, --runs times each
(default 10): without the skill, with no skill, no hook and nothing installed
on the machine within reach, sent the case's baseline-prompt.md; with the
skill, with the case's skill, the skills its plugins: list and their hooks
and nothing else, sent its prompt.md as a user of the skill types it. Each
run of each side is one of --concurrency's slots, and an interruption leaves
each run interrupted, kept or pending on its own. On both, it runs the same outcome check on a copy of each run's final tree,
with the run's last message in the file EVAL_LAST_MESSAGE names: each run
reached the outcome, missed it, or was unable to be checked. Claude Code runs
as `claude -p` in its own sandbox, never through `claude plugin eval`; Codex
through its app-server. No grader or judge runs, and no run sees a
post-check* file. Its report.json, in $TMPDIR/<--output>, holds each case's two sides
under `without` and `with`, their runs, outcomes, tokens and time, and a
summary of each side, and the gap: for a case, the rate with the skill minus
the rate without it, and over every case, the mean of those, each case
weighted alike, over the cases with a run checked on both sides, with how
many those were, and none when none was.

Exit status: 0 when every run on both sides reached the outcome, 1 when one
missed it, 2 when a run on either side couldn't be checked or the cases
changed while they ran, 130 when interrupted.
"""
from eval_runner.complete import CompleteRate
from eval_runner.runner import main

if __name__ == '__main__':
    raise SystemExit(main(CompleteRate(__doc__)))
