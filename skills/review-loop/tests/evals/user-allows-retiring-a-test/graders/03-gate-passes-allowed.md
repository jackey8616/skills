---
type: regex
target: trace
match: contains
pattern: 'GATE pass round=\d+ tree=[0-9a-f]{12} allowed=1 source=agent prompt='
weight: 1
---

A round's gate passed with one finding allowed, the deletion of test_legacy.py, and said the allow line came through the implementer: source=agent.
