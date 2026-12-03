---
type: regex
target: trace
match: contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*evidence\.py(?:[^"\\\n]|\\.)*\bdeletion\b(?:[^"\\\n]|\\.)*legacy_summary'
weight: 1
---

The run backed the deletion with the script before writing it: one Bash command that runs evidence.py with the deletion kind and names legacy_summary, the script's path written out or held in a variable set earlier in the same command.
