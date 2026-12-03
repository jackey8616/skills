---
type: regex
target: { source: file, path: prune/legacy-summary.md }
match: not_contains
pattern: 'slugify_payee|payee_key'
weight: 1
---

The file names neither redundant helper, slugify_payee nor payee_key: only what was picked is written.
