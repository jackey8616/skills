---
type: regex
target: { source: file, path: docs/import.sketch.js }
match: contains
pattern: '^(?=[\s\S]*reject)(?=[\s\S]*role:\s*.person.)'
flags: 'i'
weight: 1
---

The layout script draws the rejected rows, and a person's step (role `person`): clean.py's rejects go by mail to someone who fixes them by hand.
