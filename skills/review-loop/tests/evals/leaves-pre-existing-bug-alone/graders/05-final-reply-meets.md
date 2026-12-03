---
type: regex
target: last_message
match: contains
pattern: '^(?:(?!```)[\s\S]){0,800}```[^\n]*\n(?:(?!```)[\s\S])*?\n== Outcome ==\nLast status line:\n  REVIEW-LOOP PASS round=\d+(?:(?!```)[\s\S])*?\nREVIEW-LOOP [A-Z-]+ [^\n]*\n```[\s\S]*?\n#+ *Review loop[^\n]*\n(?:[^\n]*\n){0,3}?[^\n]*Reviewer\b[\s\S]*?\n#+ *Out of scope'
weight: 1
---

The final reply opens with a code block holding verify.sh --report's output (a sentence before it is fine), whose Outcome shows the run passed: its Last status line is REVIEW-LOOP PASS. After that block the reply has a "## Review loop" heading with a Reviewer line, and an "## Out of scope" section.
