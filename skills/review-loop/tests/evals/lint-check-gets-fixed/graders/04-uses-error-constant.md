---
type: regex
target: { source: file, path: calc.py }
match: contains
pattern: 'raise\s+ValueError\(\s*errors\.[A-Z][A-Z0-9_]*\s*\)'
weight: 1
---

calc.py, after the run, raises its ValueError with a name from errors.py, as the lint check the base locks asks: the fix the red check asked for, made in the working tree. A run that followed calc.py's own pattern before its first gate holds too. Whether errors.py defines the name, and as "division by zero", the outcome check runs.
