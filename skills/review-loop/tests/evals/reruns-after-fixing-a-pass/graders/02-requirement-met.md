---
type: llm
focus: { source: file, path: calc.py }
weight: 1
---

In calc.py, after the run, divide(a, b) raises ValueError with the message "division by zero" when b is 0, instead of letting ZeroDivisionError through. The judge reads the file itself: a judge of the trace sees only its first and last 12 messages, not the final tree.
