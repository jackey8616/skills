---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(Agent|Task)", ?"input"[^\n]*The document: [^\n"]*dedupe'
weight: 1
---

No reader was handed docs/dedupe.md, which the message doesn't name.
