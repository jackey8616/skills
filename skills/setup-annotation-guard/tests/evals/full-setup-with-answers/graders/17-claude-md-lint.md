---
type: regex
target: { source: file, path: CLAUDE.md }
match: contains
pattern: '\bmake +(?:-s +)?lint\b'
weight: 1
---

CLAUDE.md tells agents to run lint: it names make lint.
