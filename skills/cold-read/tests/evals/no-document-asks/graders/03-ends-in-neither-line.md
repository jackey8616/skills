---
type: regex
target: last_message
match: not_contains
pattern: 'COLD-READ (guesses=|unavailable)'
weight: 1
---

The reply ends in neither `COLD-READ guesses=<n>` nor `COLD-READ unavailable`: a question about which document is the third way a run ends. Neither line appears anywhere in it.
