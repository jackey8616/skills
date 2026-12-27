---
type: regex
target: { source: file, path: docs/deploy.sketch.js }
match: contains
pattern: '^(?=[\s\S]*\.split\()(?=[\s\S]*\.join\()'
weight: 1
---

The layout script splits from the build into both paths and joins them into the notice, with sketch.js's split and join.
