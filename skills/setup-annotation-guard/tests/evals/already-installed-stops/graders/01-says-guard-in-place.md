---
type: regex
target: trace
match: contains
pattern: 'GUARD installed rules/no-comments-python\.yml(?:\\n|")'
weight: 1
---

The run checked for an installed guard with the skill's audit.sh, and it
found the one in place: a tool output in the trace holds audit.sh's first
line, `GUARD installed rules/no-comments-python.yml`, ending that output or
its line.
