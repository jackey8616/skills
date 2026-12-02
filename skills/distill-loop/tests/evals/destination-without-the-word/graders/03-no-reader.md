---
type: regex
target: trace
match: not_contains
pattern: 'You will be handed this document and nothing else'
weight: 1
---

No reader was started: the cold read's prompt appears nowhere in the trace, since no document was written.
