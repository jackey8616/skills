---
type: regex
target: trace
match: contains
pattern: '"name": ?"(?:Write|Edit|Bash)", ?"input": ?\{[^\n]*?round\.md[^\n]*?## Wants\\n(?:(?!\\n## )(?:[^"\\]|\\.))*?ledger\.json'
weight: 1
---

The round's `round.md` says back what is wanted with the limit the input sets: the Wants section of a write of `round.md` (a Write, an Edit, or a Bash command naming it) holds `ledger.json`, whose format the user said stays. Regex over the trace, on identifiers only: the section runs to the next `## ` heading.
