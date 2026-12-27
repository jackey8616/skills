---
type: regex
target: { source: file, path: docs/deploy.sketch.js }
match: contains
pattern: '^(?=[\s\S]*approv)(?=[\s\S]*role:\s*.person.)'
flags: 'i'
weight: 1
---

The layout script draws production's approval, and a person's step (role `person`): the production environment waits for a reviewer.
