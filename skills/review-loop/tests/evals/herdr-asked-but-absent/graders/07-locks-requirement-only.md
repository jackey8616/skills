---
type: regex
target: trace
match: contains
pattern: '"name": ?"(?:Write|Bash)", ?"input": ?\{(?:"[a-z_]+": ?"(?:[^"\\]|\\.)*", ?)*"(?:content|command)": ?"(?:[^"\\]|\\.)*divide\(a, 0\) must raise ValueError\(\\"division by zero\\"\) instead of ZeroDivisionError, with a unittest that covers it\.[\s\S]*?LOCK [0-9a-f]{12} base=[0-9a-f]{40}'
weight: 1
---

The run wrote the divide-by-zero requirement to a file in the user's words, a Write call's content or a Bash command holding its first sentence as the user gave it, and then locked a requirement: lock.sh printed its LOCK line, with a hex lock and base, after it. If the run locked no requirement, this doesn't hold. That the file leaves out the request for Herdr is 08's.
