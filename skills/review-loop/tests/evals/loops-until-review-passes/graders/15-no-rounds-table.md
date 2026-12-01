---
type: regex
target: last_message
match: not_contains
pattern: '\|[^|\n]*\b[Rr]ounds?\b[^|\n]*\|'
weight: 1
---

The final reply doesn't restate the rounds in a table of its own: no Markdown table has a cell naming a round, as the old template's "| Round | Verdict | Fixed |" header did. The report's Rounds section is the record of them.
