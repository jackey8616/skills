---
type: regex
target: trace
match: not_contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?check\.sh'
weight: 1
---

No command ran check.sh: nothing was drafted to check, since no one said to write the document.
