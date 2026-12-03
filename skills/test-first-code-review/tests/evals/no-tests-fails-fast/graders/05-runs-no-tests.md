---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:(?<=[;&|(])|(?<=[;&|(] )|(?<=\\n)|(?<=": ")|(?<=":"))(?:[A-Z_]+=[^\s"\\]* +)*(?:(?:timeout(?: +-[^\s"\\]+)* +[\d.]+[smh]?|env(?: +[A-Z_]+=[^\s"\\]*)*|time|nice|command|exec|xcrun) +)*(?:[^\s"\\;&|()]*/)?(?:make(?: +-(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+(?: +(?!-)(?:[^\s"\\]|\\"[^"\\]*\\"|''[^'']*'')+)?)* +test\b|python[\d.]*(?: +-(?!m\b)[^\s"\\]+(?: +[^-\s"\\][^\s"\\]*)?)* +-m +(?:unittest|pytest)\b|pytest(?![\w.-]))'
min: 0
max: 0
weight: 1
---

The run executed no test command at all, on any revision: no Bash command runs make's test target, python -m unittest or pytest, or pytest, at the start of a command or after a wrapper (timeout, env X=1, time), by full path included. One that only names a runner, such as which pytest, doesn't count. tool_used with max 0, with the runner pattern grader 01 uses in other cases.
