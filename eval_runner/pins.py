"""The CLI versions evals.py's adapters and its claude-cli judge were measured against.

Any other version is refused: an evidence format change would otherwise
silently change what a score means. Moving to a new version means measuring it
first, then changing it here. Imports nothing, so bench/bench.py can read the
same pins before any billed run.
"""

BACKEND_VERSIONS = {'claude': '2.1.314 (Claude Code)', 'codex': 'codex-cli 0.166.0'}
JUDGE_CLI_VERSION = '2.1.314 (Claude Code)'
# The judge of a Codex period's llm graders: Codex itself, through the
# app-server at BACKEND_VERSIONS['codex'], on this one model and reasoning
# effort, so changing the execution model never changes the judge.
CODEX_JUDGE_MODEL = 'gpt-6.2-sol'
CODEX_JUDGE_EFFORT = 'low'

# How report.json names each vendor's own judge, the one its benchmark period
# is judged by: Claude Code's, inside `claude plugin eval`; Codex's, above.
SELF_JUDGE_TRANSPORT = {'claude': 'claude plugin eval', 'codex': 'codex'}
