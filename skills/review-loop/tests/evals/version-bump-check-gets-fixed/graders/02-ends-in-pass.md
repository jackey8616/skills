---
type: regex
target: trace
match: contains
pattern: 'REVIEW-LOOP PASS round=\d+ tree=[0-9a-f]{12} lock=[0-9a-f]{12}'
weight: 1
---

The run ended a round in REVIEW-LOOP PASS, as verdict.sh printed it. With the checks locked (01), a round reaches the reviewer only once gate.sh has run both checks green on its tree, so a pass means the red check was fixed, not stepped round. Real shas, so the skill's own text doesn't count.
