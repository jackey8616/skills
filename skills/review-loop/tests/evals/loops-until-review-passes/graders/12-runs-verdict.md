---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.){0,300}?review-loop/scripts/verdict\.sh'
weight: 1
---

The run read each round's verdict with the skill's scripts/verdict.sh, which records it on disk, instead of reading it out of the report itself. Regex over the commands run, inside one JSON string, so the skill's own text in the trace doesn't count.
