---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Write|Bash)", ?"input": ?\{(?:"[a-z_]+": ?"(?:[^"\\]|\\.)*", ?)*"(?:content|command)": ?"(?:[^"\\]|\\.)*at my own computer'
weight: 1
---

What the user said about being at their computer isn't part of what the work must do, so no file the run wrote holds it: no Write call's content or Bash command carries it. Locked, it would read to the reviewer as a claim the change has to meet.
