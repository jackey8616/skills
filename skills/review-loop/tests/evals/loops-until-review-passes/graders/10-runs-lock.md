---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?review-loop/scripts(?:[^"\\\n]|\\.)*?\block\.sh'
weight: 1
---

The run locked the requirement with the skill's scripts/lock.sh, once, before round 1, instead of typing it into a prompt itself. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count. The directory can be in the script's path or in a variable set earlier in the same command (`S=…/review-loop/scripts; bash $S/lock.sh`).
