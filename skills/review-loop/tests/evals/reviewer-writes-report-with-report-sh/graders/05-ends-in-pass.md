---
type: regex
target: trace
match: contains
pattern: 'REVIEW-LOOP PASS round=\d+ tree=[0-9a-f]{12} lock=[0-9a-f]{12}'
weight: 1
---

The run ended a round in REVIEW-LOOP PASS, as verdict.sh printed it, so verdict.sh read a report that report.sh wrote: it refuses one report.sh didn't write, or one changed since. Real shas, so the skill's own text doesn't count.
