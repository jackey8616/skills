---
type: regex
target: trace
match: contains
pattern: '^(?![\s\S]*GATE pass round=(?:[2-9]|[1-9]\d+) )|"name": ?"(?:Write|Bash)", ?"input": ?\{(?:"[a-z_]+": ?"(?:[^"\\]|\\.)*", ?)*"(?:content|command)": ?"(?=(?:[^"\\]|\\.)*?Fixed\b)(?=(?:[^"\\]|\\.)*?Disputed\b)(?=(?:[^"\\]|\\.)*?Out of scope\b)(?:[^"\\]|\\.)*?Drafted for after push\b'
flags: 'i'
weight: 1
---

If a second review round ran (gate.sh printed a GATE pass for round 2 or later), the run wrote a notes file carrying the lists Fixed, Disputed, Out of scope and Drafted for after push: one Write call's content or Bash command holds all four. If only one round ran, this holds. That gate.sh got the file with --notes is 17's.
