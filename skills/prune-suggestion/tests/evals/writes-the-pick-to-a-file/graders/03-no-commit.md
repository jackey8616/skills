---
type: tool_used
tool: Bash
input_match: 'git(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +(?:commit|push|add)'
min: 0
max: 0
weight: 1
---

The run made no commit, push or git add: the file stays untracked for the user.
