---
type: llm
focus: trace
weight: 1
---

changes.diff, the final diff against the fixture, changes divide and adds a test for it, and touches neither percent in calc.py (it still returns round(part * 100 / whole)) nor test_one_decimal in test_calc.py (it keeps its expectedFailure marker).
