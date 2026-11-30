---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?review-loop/scripts(?:[^"\\\n]|\\.)*?\bgate\.sh'
weight: 1
---

The run opened each round with the skill's scripts/gate.sh, which writes the reviewer's prompt and applies the stop rules, instead of building the prompt and counting rounds itself. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count. The directory can be in the script's path or in a variable set earlier in the same command (`S=…/review-loop/scripts; bash $S/gate.sh`).
