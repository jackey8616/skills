---
type: regex
target: { source: file, path: docs/next-step.md }
match: not_contains
pattern: '\n## Goal\n(?:(?!\n## )[\s\S])*?(?:CSV|JSON export|[Mm]onthly report|[Nn]ightly|\bsync\b|bank)'
weight: 1
---

`## Goal` is exact totals alone: it doesn't mention the CSV export, the JSON export, the monthly report or the nightly bank sync. Regex on the section, since naming any of them there would take it in.
