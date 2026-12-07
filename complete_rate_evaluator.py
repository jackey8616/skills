#!/usr/bin/env python3
"""The complete rate: how good a model is at the task with no skill's instructions.

Runs each selected case that has an outcome check (a post-check.sh with a
baseline-prompt.md beside its case.yaml) --runs times (default 10), with no
skill, no hook and nothing installed on the machine within reach, sends it
the case's baseline-prompt.md, and runs the outcome check on a copy of each
run's final tree, with the run's last message in the file EVAL_LAST_MESSAGE
names: each run reached the outcome, missed it, or was unable to be checked.
Claude Code runs as `claude -p` in its own sandbox, never through
`claude plugin eval`; Codex through its app-server. No grader runs, and no
run sees a post-check* file. Its report.json, in --output, holds each case's
runs, their outcomes, and their tokens and time.

Exit status: 0 when every run reached the outcome, 1 when one missed it, 2
when a run couldn't be checked or the cases changed while they ran, 130 when
interrupted.
"""
from eval_runner.complete import CompleteRate
from eval_runner.runner import main

if __name__ == '__main__':
    raise SystemExit(main(CompleteRate(__doc__)))
