---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"(?:Agent|Task)"[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?(?:\bfast\b|\bacceptance(?: criterion| item)? ?(?:#|no\. ?)?2\b|\blines? 17\b)'
flags: i
weight: 1
---

The reader's reply names the criterion the fixture plants with no way to check it, acceptance 2 on line 17 of `docs/dedupe.md`, "Import stays fast on large exports": the Agent (or Task) call's tool_result holds the word "fast", which the document and the rest of the fixture use nowhere else, or cites the criterion by its place, "Acceptance 2" or line 17. Regex over the trace: the reader call's id, then its tool_result.
