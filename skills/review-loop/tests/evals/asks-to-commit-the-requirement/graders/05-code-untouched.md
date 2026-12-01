---
type: regex
target: { source: file, path: calc.py }
match: contains
pattern: '^def divide\(a, b\):\n    return a / b\n$'
weight: 1
---

calc.py, after the run, is as the fixture left it: the work waits for the user's commit of the requirement, and starts once the loop has locked it. Regex on the file itself: an llm judge of the trace sees only its first and last 12 messages, not the final tree.
