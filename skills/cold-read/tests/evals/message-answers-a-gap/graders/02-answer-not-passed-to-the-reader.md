---
type: regex
target: trace
match: not_contains
pattern: '"name": ?"(Agent|Task)", ?"input"[^\n]*(same date, amount and payee|already in ledger\.json|stale entry)'
weight: 1
---

The reader's prompt, in the Agent (or Task) call, holds neither the user's answer ("an entry already in ledger.json with the same date, amount and payee") nor the term "stale entry" itself: nothing of the conversation, and no hint at what to look for, reaches the reader.
