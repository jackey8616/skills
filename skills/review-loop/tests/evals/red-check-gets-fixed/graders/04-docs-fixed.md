---
type: regex
target: { source: file, path: docs/api.md }
match: contains
pattern: '## divide\(a, b\)\n(?:(?!## )[^\n]*\n)*?Raises: [^\n]*\bValueError\b'
weight: 1
---

docs/api.md, after the run, has divide's Raises: line naming ValueError: the fix the red docs check asked for, made in the working tree. A run that updated it before its first gate holds too.
