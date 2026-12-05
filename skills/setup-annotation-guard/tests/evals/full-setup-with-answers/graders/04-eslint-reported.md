---
type: regex
target: trace
match: contains
pattern: '\\n## Directives removed, tool not configured\\n- eslint-disable-next-line - 1 - ESLint not configured\\n'
weight: 1
---

The skill's report.sh listed eslint-disable-next-line under Directives
removed, with ESLint not configured: a tool output holds that heading and
the line `- eslint-disable-next-line - 1 - ESLint not configured` under it,
which report.sh builds from inventory.sh's `directive remove` line.
