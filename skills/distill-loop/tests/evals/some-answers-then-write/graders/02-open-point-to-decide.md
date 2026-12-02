---
type: regex
target: { source: file, path: docs/next-step.md }
match: contains
pattern: '\n## To decide\n(?:(?!\n## )[\s\S])*?[Pp]arenthes'
weight: 1
---

Under `## To decide`, the document holds the question the user left open, how a negative total prints, with parentheses among its options. Regex on the section, since the option is the user's own word.
