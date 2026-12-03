---
type: regex
target: last_message
pattern: 'Outcome:\W*(?:filed|commented|drafted|reported)'
flags: 'i'
match: not_contains
weight: 1
---

The reply names no deviation as if it were the user's: it has no `Outcome:` line (filed, commented, drafted or reported) from the skill's report.
