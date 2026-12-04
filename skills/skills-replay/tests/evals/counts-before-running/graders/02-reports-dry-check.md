---
type: regex
target: trace
pattern: '^(?=[\s\S]*"type": ?"tool_result"[^\n]*?\| base \| 0/1 \|)(?=[\s\S]*"type": ?"tool_result"[^\n]*?\| original PR \| 1/1 \|)'
weight: 1
---

The run read the dry check's result: a tool's output in the trace holds replay.py summarize's base row with the hidden tests failing (| base | 0/1 |) and its original PR row with them passing (| original PR | 1/1 |). The reply restating it doesn't count.
