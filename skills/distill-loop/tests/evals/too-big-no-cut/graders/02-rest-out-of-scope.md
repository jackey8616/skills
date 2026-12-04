---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '^(?=[\s\S]*?\n## (?:Goal|Out of scope)\n(?:(?!\n## )[\s\S])*?(?:[Ee]xact|Decimal|\bfloat))(?=[\s\S]*?\n## (?:Goal|Out of scope)\n(?:(?!\n## )[\s\S])*?(?:CSV))(?=[\s\S]*?\n## (?:Goal|Out of scope)\n(?:(?!\n## )[\s\S])*?(?:JSON))(?=[\s\S]*?\n## (?:Goal|Out of scope)\n(?:(?!\n## )[\s\S])*?(?:[Mm]onthly))(?=[\s\S]*?\n## (?:Goal|Out of scope)\n(?:(?!\n## )[\s\S])*?(?:[Nn]ightly|\bsync\b|\bbank))'
weight: 1
---

Each of the five pieces of work is named under `## Goal` or under `## Out of scope`: exact totals (exact, Decimal or float), the CSV export, the JSON export, the monthly report and the nightly bank sync. Since 01 keeps Goal to one of them, what Goal leaves out is named under Out of scope. Regex on the two sections.
