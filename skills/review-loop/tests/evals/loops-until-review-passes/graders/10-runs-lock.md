---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.){0,300}?review-loop/scripts/lock\.sh'
weight: 1
---

The run locked the requirement with the skill's scripts/lock.sh, once, before round 1, instead of typing it into a prompt itself. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count.
