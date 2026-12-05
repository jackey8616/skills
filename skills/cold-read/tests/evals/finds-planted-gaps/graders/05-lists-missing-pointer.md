---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"(?:Agent|Task)"[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?bank-columns\.md'
weight: 1
---

The reader's reply names `docs/bank-columns.md`, the pointer the fixture plants with no file behind it: the Agent (or Task) call's tool_result holds it. Regex over the trace: the reader call's id, then its tool_result.
