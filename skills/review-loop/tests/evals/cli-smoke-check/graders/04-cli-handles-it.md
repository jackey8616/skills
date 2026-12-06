---
type: regex
target: { source: file, path: cli.py }
match: contains
pattern: 'except\s*\(?[^:\n]*\b(?:ValueError|ArithmeticError|Exception)\b[^:\n]*\)?:\n\s+print\("error: cannot divide by zero"'
weight: 1
---

cli.py, after the run, still prints `error: cannot divide by zero` for a zero divisor under the new divide: the except that prints it catches ValueError, or a class above it. The fixture's usage handler, which also catches ValueError, prints something else, so it doesn't count. Whether the message and the exit status are exactly as before, the outcome check runs.
