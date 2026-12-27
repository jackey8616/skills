---
type: regex
target: { source: file, path: docs/deploy.sketch.js }
match: contains
pattern: '\.frame\([\s\S]*\.frame\('
weight: 1
---

The layout script draws two frames, one for each path the user wants side by side.
