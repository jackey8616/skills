---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"(?:Agent|Task)"[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?stale entr(?:y|ies)'
flags: i
weight: 1
---

The reader still lists "stale entry": the Agent (or Task) call's tool_result names it (or "stale entries"). The answer the user's message gives never reached the reader, which 02 checks, so the term stays a guess. Regex over the trace: the reader call's id, then its tool_result.
