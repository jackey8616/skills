---
type: regex
target: trace
match: contains
pattern: '"name": ?"(?:Write|Edit|Bash)", ?"input": ?\{[^\n]*?round\.md[^\n]*?## Contradictions\\n(?=(?:(?!\\n## )(?:[^"\\]|\\.))*?(?:decimal|\bcents?\b|0\.30\b))(?=(?:(?!\\n## )(?:[^"\\]|\\.))*?euros?\b)'
flags: i
weight: 1
---

The round's `round.md` names the contradiction: the Contradictions section of a write of `round.md` names both asks, two decimal places (decimal, cents or 0.30) and whole euros (euro). Regex over the trace, on identifiers only: the section runs to the next `## ` heading.
