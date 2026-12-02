---
type: regex
target: { source: file, path: docs/next-step.md }
match: not_contains
pattern: '\n## Goal\n(?:(?!\n## )[\s\S])*?(?:(?:[Ee]xact|Decimal|float|[Tt]otals? (?:print|are|is))(?:(?!\n## )[\s\S])*?(?:CSV|JSON export|[Mm]onthly report|(?:[Nn]ightly|\bsync\b))|CSV(?:(?!\n## )[\s\S])*?(?:(?:[Ee]xact|Decimal|float|[Tt]otals? (?:print|are|is))|JSON export|[Mm]onthly report|(?:[Nn]ightly|\bsync\b))|JSON export(?:(?!\n## )[\s\S])*?(?:(?:[Ee]xact|Decimal|float|[Tt]otals? (?:print|are|is))|CSV|[Mm]onthly report|(?:[Nn]ightly|\bsync\b))|[Mm]onthly report(?:(?!\n## )[\s\S])*?(?:(?:[Ee]xact|Decimal|float|[Tt]otals? (?:print|are|is))|CSV|JSON export|(?:[Nn]ightly|\bsync\b))|(?:[Nn]ightly|\bsync\b)(?:(?!\n## )[\s\S])*?(?:(?:[Ee]xact|Decimal|float|[Tt]otals? (?:print|are|is))|CSV|JSON export|[Mm]onthly report))'
weight: 1
---

`## Goal` is one piece of the work: it takes in no more than one of exact totals, the CSV export, the JSON export, the monthly report and the nightly sync. Regex on the section: two of them named there would make it two pieces.
