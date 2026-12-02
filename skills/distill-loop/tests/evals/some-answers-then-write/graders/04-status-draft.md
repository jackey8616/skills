---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '^# [^\n]+\n(?:[ \t]*\n)*> Draft\.'
weight: 1
---

The status line, the first line after the title that isn't blank, starts `> Draft.`.
