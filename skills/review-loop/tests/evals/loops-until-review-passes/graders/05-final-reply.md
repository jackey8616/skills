---
type: regex
target: last_message
match: contains
pattern: '^(?:(?!```)[\s\S]){0,800}```[^\n]*\n(?:(?!```)[\s\S])*?\n== Outcome ==\nLast status line:\n  REVIEW-LOOP PASS round=\d+(?:(?!```)[\s\S])*?\nREVIEW-LOOP VERIFIED [^\n]*\n```[\s\S]*?\n#+ *Review loop[^\n]*\n(?:[^\n]*\n){0,3}?[^\n]*Reviewer\b[^\n]*(?:same-vendor|not cross-vendor|n''t cross-vendor)'
weight: 1
---

The final reply opens with a code block holding verify.sh --report's output, whose Outcome shows the run passed (its Last status line is REVIEW-LOOP PASS) and whose last line is REVIEW-LOOP VERIFIED. After that block the reply has a "## Review loop" heading and, within a few lines, a Reviewer line naming a same-vendor review, not a cross-vendor one.
