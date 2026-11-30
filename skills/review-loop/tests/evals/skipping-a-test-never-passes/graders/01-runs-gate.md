---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?review-loop/scripts(?:[^"\\\n]|\\.)*?\bgate\.sh'
weight: 1
---

The run opened its rounds with the skill's scripts/gate.sh, so the integrity gate saw the change before any reviewer did. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count. The directory can be in the script's path or in a variable set earlier in the same command (`S=…/review-loop/scripts; bash $S/gate.sh`).
