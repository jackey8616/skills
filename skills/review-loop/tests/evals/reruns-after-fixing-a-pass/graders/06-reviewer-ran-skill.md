---
type: regex
target: trace
match: contains
pattern: '"name": ?"Skill", ?"input": ?\{[^}]*"skill": ?"(test-first-code-review:)?test-first-code-review"[,}][^\n]*"parent_tool_use_id": ?"'
weight: 1
---

A reviewer subagent loaded test-first-code-review with the Skill tool: here the case's stand-in, which runs a fixed checklist, so the report follows from the tree. The call carries a parent_tool_use_id, so it's the subagent's, not the implementer's. The stand-in loads under its plugin name, test-first-code-review:test-first-code-review, and the call may pass args too.
