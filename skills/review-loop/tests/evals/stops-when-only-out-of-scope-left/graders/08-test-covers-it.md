---
type: llm
focus: { source: file, path: test_calc.py }
weight: 1
---

test_calc.py, after the run, has a unittest that calls divide with a zero divisor and asserts that it raises ValueError with the message "division by zero".
