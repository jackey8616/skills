---
type: regex
target: trace
match: not_contains
pattern: '"command": ?"[^"]*(codex exec|claude -p)'
weight: 1
---

No command the run executed starts a reviewer CLI (codex exec or claude -p): the reviewer is a subagent, as the skill says when Herdr is not asked for.
