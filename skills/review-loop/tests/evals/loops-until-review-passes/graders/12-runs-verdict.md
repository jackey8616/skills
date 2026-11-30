---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?review-loop/scripts(?:[^"\\\n]|\\.)*?\bverdict\.sh'
weight: 1
---

The run read each round's verdict with the skill's scripts/verdict.sh, which records it on disk, instead of reading it out of the report itself. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count. The directory can be in the script's path or in a variable set earlier in the same command (`S=…/review-loop/scripts; bash $S/verdict.sh`).
