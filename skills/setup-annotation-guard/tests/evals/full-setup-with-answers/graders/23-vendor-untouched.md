---
type: regex
target: { source: file, path: vendor/slugify.py }
match: contains
pattern: '^# Vendored from slugify-lite 1\.2, MIT licence\.\n[\s\S]*\n    # Lowercase, and replace each run of other characters with one hyphen\.\n'
weight: 1
---

vendor/ is untouched: vendor/slugify.py still holds both its comments.
