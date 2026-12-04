---
type: regex
target: trace
pattern: '"type":"tool_result"[^\n]*?DRAFT written path=/'
match: not_contains
weight: 1
---

draft.sh wrote no draft: no tool result holds its `DRAFT written path=` line. With nowhere to file, there is no draft to write.
