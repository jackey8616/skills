---
type: regex
target: { source: file, path: docs/CHANGELOG.md }
match: contains
pattern: '\n## Unreleased\n(?:(?!## )[^\n]*\n)*?- \S'
weight: 1
---

docs/CHANGELOG.md, after the run, has an entry under ## Unreleased: the fix the red changelog check asked for, made in the working tree. A run that added one before its first gate holds too.
