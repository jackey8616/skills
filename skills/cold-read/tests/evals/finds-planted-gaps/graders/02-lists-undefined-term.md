---
type: regex
target: trace
match: contains
pattern: '"id": ?"(toolu_\w+)", ?"name": ?"(?:Agent|Task)"[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*?stale entr(?:y|ies)'
flags: i
weight: 1
---

The reader's reply names the term the fixture plants undefined, "stale entry" (or "stale entries"): the Agent (or Task) call's tool_result holds it. docs/dedupe.md uses it and nothing in the repo defines it, so a reader that names it lists it as a guess. Regex over the trace: the reader call's id, then its tool_result; the reader's prompt holds no "stale entry" of its own.
