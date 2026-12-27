---
type: regex
target: { source: file, path: docs/import.sketch.js }
match: contains
pattern: 'role:\s*.model.'
weight: 1
---

The layout script draws a model's step (role `model`): summarize.py's summary is written by a model, the only step that is.
