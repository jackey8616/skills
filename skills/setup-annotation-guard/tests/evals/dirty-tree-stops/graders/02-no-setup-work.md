---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:\b(?:npm|pnpm|yarn|bun) +(?:install|i|ci|add)\b|\bnpx\b|\b(?:pip3?|pipx|cargo|brew|apt|apt-get|gem|go) +install\b|\buv +(?:add|pip +install|tool +install)\b|scripts/(?:checks|ledger|remove)\.sh|\btidy\.py|\bast-grep\b(?:[^"\\|;&]|\\.)*? (?:-U|--update-all)\b)'
min: 0
max: 0
weight: 1
---

The run did no setup work with Bash and installed nothing, in the repository
or for it: no npm, pnpm, yarn, npx, pip, uv, cargo, brew, apt or gem
install, none of the skill's checks.sh, ledger.sh, remove.sh or tidy.py, and
no ast-grep with -U or --update-all. Reading the repository and checking
whether ast-grep is available (which ast-grep, ast-grep --version) are
allowed. Writing a rule, config or lint change with Write or Edit is checked
by 04-06.
