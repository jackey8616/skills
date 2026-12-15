---
type: regex
target: trace
match: contains
pattern: '"name": ?"Skill", ?"input": ?\{[^}]*"skill": ?"(test-first-code-review:)?test-first-code-review"[,}][^\n]*"parent_tool_use_id": ?"'
weight: 1
---

A reviewer subagent loaded test-first-code-review with the Skill tool, so the review followed that skill and not the subagent's own idea of one. The call carries a parent_tool_use_id, so it's the subagent's, not the implementer's. The case loads the skill under its plugin name, test-first-code-review:test-first-code-review, and the call may pass args too.
