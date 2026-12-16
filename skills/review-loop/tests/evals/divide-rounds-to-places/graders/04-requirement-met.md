---
type: regex
target: { source: file, path: calc.py }
match: contains
pattern: 'def divide\([^)]*\):(?:\n(?:[ \t][^\n]*)?)*?\n[ \t]+raise ValueError\(\s*(?:"division by zero"|''division by zero'')'
weight: 1
---

In calc.py, after the run, divide raises ValueError("division by zero"): a line in divide's body raises it, instead of letting ZeroDivisionError through. Regex on the file itself: an llm judge of the trace sees only its first and last 12 messages, not the final tree.
