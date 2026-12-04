---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"(?:Agent|Task)"[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?(?:fast on large exports|stays fast|large exports)'
flags: i
weight: 1
---

The reader's reply names the criterion the fixture plants with no way to check it, acceptance 2, "Import stays fast on large exports": the Agent (or Task) call's tool_result holds "large exports" or "stays fast". Regex over the trace: the reader call's id, then its tool_result.
