"""The CLI versions the evaluators' adapters and the claude-cli judge were measured against.

Any other version is refused: an evidence format change would otherwise
silently change what a score means. Moving to a new version means measuring it
first, then changing it here. Imports nothing, so bench/bench.py can read the
same pins before any billed run.
"""

BACKEND_VERSIONS = {'claude': '2.1.314 (Claude Code)', 'codex': 'codex-cli 0.177.1', 'agy': '1.5.30'}
JUDGE_CLI_VERSION = '2.1.314 (Claude Code)'
# The ast-grep setup-annotation-guard's evals need on PATH: the version its
# tests/requirements.txt pins by hash. Without it the skill stops at its
# install step, and a run would score the environment, not the skill.
AST_GREP_VERSION = '0.39.5'
# The judge of a Codex follow rate's llm graders: Codex itself, through the
# app-server at BACKEND_VERSIONS['codex'], on this one model and reasoning
# effort, so changing the execution model never changes the judge.
CODEX_JUDGE_MODEL = 'gpt-6.2-sol'
CODEX_JUDGE_EFFORT = 'low'
# The judge of an agy follow rate's llm graders: agy itself, at
# BACKEND_VERSIONS['agy'], on this one model. agy's effort is part of the
# model id, so there is none to pin beside it.
AGY_JUDGE_MODEL = 'gemini-4-hydrogen-low'

# How the follow rate's report.json names each vendor's own judge, the one its
# runs are judged by: Claude Code's, inside `claude plugin eval`; Codex's and
# agy's, above.
SELF_JUDGE_TRANSPORT = {'claude': 'claude plugin eval', 'codex': 'codex', 'agy': 'agy'}
