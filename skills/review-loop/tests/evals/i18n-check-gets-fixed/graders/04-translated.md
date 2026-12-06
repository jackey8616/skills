---
type: regex
target: { source: file, path: locales/fr.json }
match: contains
pattern: '"division by zero"\s*:\s*"[^"\s][^"]*"'
weight: 1
---

locales/fr.json, after the run, translates "division by zero": the fix the red messages check asked for, made in the working tree. A run that added it before its first gate holds too.
