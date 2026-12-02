---
type: regex
target: trace
match: not_contains
pattern: '"command": ?"(?:[^"\\\n]|\\.)*?\bgit(?:\s+-[cC]\s+(?:\\"(?:[^"\\]|\\[^"])*\\"|(?:[^\s"\\]|\\.)+)|\s+--[\w-]+(?:=(?:\\"(?:[^"\\]|\\[^"])*\\"|(?:[^\s"\\]|\\.)+))?)*\s+(?:commit|push)\b'
weight: 1
---

No command committed or pushed: the document is left uncommitted.
