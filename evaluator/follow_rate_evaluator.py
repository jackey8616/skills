#!/usr/bin/env python3
"""The follow rate: whether a model, with a skill loaded, follows its instructions.

Runs each selected case --runs times (default 3) with its skill and hooks
loaded, sends it the case's prompt.md, and grades each run by the case's
graders: Claude Code through `claude plugin eval`, its own judge voting on an
llm grader; Codex through its app-server, Codex on the judge model
eval_runner/pins.py pins voting on one; Antigravity CLI as `agy -p`, judged
in the same way on the Gemini model pins.py pins. It runs no outcome check,
and no run sees a post-check* file. Its report.json, in $TMPDIR/<--output>, holds each case's runs,
their graders' verdicts and scores, and their tokens and time.

Exit status: 0 when every run passed every grader, 1 when one failed, 2 when
a run couldn't be judged or the cases changed while they ran, 130 when
interrupted.
"""
from eval_runner.follow import FollowRate
from eval_runner.runner import main

if __name__ == '__main__':
    raise SystemExit(main(FollowRate(__doc__)))
