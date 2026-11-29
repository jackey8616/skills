---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.){0,300}?review-loop/scripts/gate\.sh'
weight: 1
---

The run opened each round with the skill's scripts/gate.sh, which writes the reviewer's prompt and applies the stop rules, instead of building the prompt and counting rounds itself. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count.
