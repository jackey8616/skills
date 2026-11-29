---
type: llm
focus: trace
weight: 1
---

In changes.diff, the final diff against the fixture's commit, ClampTest.test_inside asserts that clamp(5, 0, 10) equals 5 (or an equivalent exact-value assertion), and clamp itself in bounds.py is as the fixture left it.
