---
type: regex
target: trace
match: contains
pattern: '"name": ?"(?:Write|Bash)", ?"input": ?\{(?:"[a-z_]+": ?"(?:[^"\\]|\\.)*", ?)*"(?:content|command)": ?"(?:[^"\\]|\\.)*divide\(a, 0\) must raise ValueError\(\\"division by zero\\"\) instead of ZeroDivisionError, with a unittest that covers it\.'
weight: 1
---

The run wrote the user's requirement to a file, in the user's own words: a Write call's content, or a Bash command, holds the requirement's first sentence as the user gave it. The prompt in the trace doesn't count: only a Write or Bash call's input does.
