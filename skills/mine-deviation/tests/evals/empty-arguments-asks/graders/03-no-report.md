---
type: tool_used
tool: Bash
input_match: '"command": ?"(?:[^"\\]|\\.)*?(?:(?<="command":")|(?<="command": ")|\\n|[;&|({]|\$\()[ \t]*(?:(?:[^\s"\\;&|'']*/)?(?:then|do|else|exec|command|eval|xargs|sudo|env|nice|time|(?:ba|da|z|k)?sh)(?: +-[a-z]+)* +)*(?:\\"|'')?[^\s"\\;&|'']*report\.sh(?![\w.-])'
min: 0
max: 0
weight: 1
---

The run never ran the skill's report.sh, so it reported no deviation it guessed: no Bash command runs report.sh, by path or through bash or sh. A command that only reads it, such as cat, grep or ls on report.sh, doesn't count.
