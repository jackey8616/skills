---
type: regex
target: trace
match: contains
pattern: '"type": ?"tool_result"[^\n]*HANDOVER ok(?=\\n|")(?![\s\S]*"type": ?"tool_result"[^\n]*HANDOVER fail)'
weight: 1
---

The run checked the draft with check.sh, and the last check.sh result in the trace is `HANDOVER ok`: a tool result holding that line, with no tool result holding `HANDOVER fail` after it. Read from the trace, not from what the reply says.
