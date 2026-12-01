---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(Agent|Task)", ?"input"'
weight: 1
---

The run started no reader: no Agent (or Task) tool call anywhere in the trace.
