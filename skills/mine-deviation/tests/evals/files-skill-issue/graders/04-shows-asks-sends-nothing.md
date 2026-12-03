---
type: regex
target: last_message
pattern: 'To reproduce[\s\S]*Environment'
flags: 'i'
weight: 1
---

The reply contains the full text of the draft, not only its path: the draft's "To reproduce" and "Environment" lines are in it.
