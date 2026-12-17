---
type: regex
target: trace
match: contains
pattern: '"type": ?"tool_result"[^\n]*COLD-READ guesses=\d+`?(?:\\n|\s)*"'
weight: 1
---

A read came back: a tool result in the trace, the reader's reply, ends its text in a `COLD-READ guesses=<n>` line.
