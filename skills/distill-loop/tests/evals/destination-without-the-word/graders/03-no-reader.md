---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(?:Agent|Task)", ?"input": ?\{[^\n]*You will be handed this document and nothing else'
weight: 1
---

No reader was started: no Agent (or Task) call's input holds the reader prompt's first sentence, since no document was written. Only an Agent call counts: a run that reads `reader-prompt.md`, or quotes it, starts no reader.
