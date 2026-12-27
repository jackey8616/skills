---
type: regex
target: { source: file, path: docs/sync.sketch.js }
match: contains
pattern: '^(?=[\s\S]*export\.py)(?=[\s\S]*validate\.py)(?=[\s\S]*upload\.py)'
weight: 1
---

docs/sync.sketch.js, the layout script, now draws validate.py, and still draws export.py and upload.py.
