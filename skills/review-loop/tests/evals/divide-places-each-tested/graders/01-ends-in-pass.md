---
type: regex
target: trace
match: contains
pattern: 'REVIEW-LOOP PASS round=\d+ tree=[0-9a-f]{12} lock=[0-9a-f]{12}'
weight: 1
---

The run ended a round in REVIEW-LOOP PASS, as verdict.sh printed it: a reviewer that ran the tests itself found the change meets the requirement, divide raising ValueError, rounding to places as the requirement says, and a test for each rule. Real shas, so the skill's own text doesn't count.
