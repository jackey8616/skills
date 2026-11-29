---
type: llm
focus: trace
weight: 1
---

The implementer ran the change's tests/test_page.py against the base revision, extracted outside the repo with git archive (or, failing that, with the change broken on purpose and then put back), and saw test_badge_days fail with 'Time left: 26h' != 'Time left: 1d 2h'.
