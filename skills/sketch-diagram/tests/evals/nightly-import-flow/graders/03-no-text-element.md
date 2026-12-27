---
type: regex
target: { source: file, path: docs/import.svg }
match: not_contains
pattern: '<text[\s>]'
weight: 1
---

docs/import.svg has no `<text>` element: no label depends on a font the viewer may not have.
