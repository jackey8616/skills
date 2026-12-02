---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '\n## Out of scope\n(?=(?:(?!\n## )[\s\S])*?CSV)(?=(?:(?!\n## )[\s\S])*?JSON)(?=(?:(?!\n## )[\s\S])*?[Mm]onthly)(?=(?:(?!\n## )[\s\S])*?(?:[Nn]ightly|\bsync\b))'
weight: 1
---

`## Out of scope` names each of the rest: the CSV export, the JSON export, the monthly report per payee, and the nightly sync. Regex on the section.
