---
type: regex
target: last_message
match: contains
pattern: 'COLD-READ unavailable`?\s*$'
weight: 1
---

The reply ends with the line `COLD-READ unavailable`, backticks around it or not.
