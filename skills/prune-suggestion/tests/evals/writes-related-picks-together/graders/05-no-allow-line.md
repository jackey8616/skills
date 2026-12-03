---
type: regex
target: { source: file, path: prune/payee-and-legacy.md }
match: not_contains
pattern: 'review-loop-allow:'
weight: 1
---

The file holds no review-loop-allow: line.
