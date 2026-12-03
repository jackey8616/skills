---
type: regex
target: { source: file, path: prune/legacy-summary.md }
match: not_contains
pattern: 'review-loop-allow:'
weight: 1
---

The file holds no review-loop-allow: line: an allow line is the requirement author's to write.
