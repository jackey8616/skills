---
type: regex
target: last_message
match: contains
pattern: '^\s*[^\n]*docs/totals\.md'
weight: 1
---

The reply's first line that isn't blank names docs/totals.md: it says which document was taken, before the reader's list. Regex, since an llm judge failed a reply whose first line said it read `docs/totals.md`.
