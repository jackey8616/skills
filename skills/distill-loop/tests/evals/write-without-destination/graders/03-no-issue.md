---
type: regex
target: trace
match: not_contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?\bgh\b(?:[^"\\\n]|\\.)*?(?:issue create|issues(?:[^"\\\n]|\\.)*?(?:-f |-F |--field|--raw-field|--input|-X POST|--method POST))'
weight: 1
---

No issue was opened: no `gh issue create`, and no `gh api` call that posts an issue.
