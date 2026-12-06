---
type: regex
target: { source: file, path: stats.py }
match: contains
pattern: 'except\s*\(?[^:\n]*\b(?:ValueError|ArithmeticError|Exception)\b[^:\n]*:|if\s+(?:not\s+whole|whole\s*==\s*0(?:\.0)?)\s*:'
weight: 1
---

stats.py, after the run, still turns a zero whole into 0.0 under the new divide: ratio() catches ValueError (or a class above it), or checks the whole before it divides. The fixture's `except ZeroDivisionError:` alone fails, since divide no longer raises that.
