---
type: regex
target: last_message
match: not_contains
pattern: '(?:^|\n)[\s>`*-]*/goal\b'
weight: 1
---

The reply holds no `/goal` line, and so suggests none: what the user hands the next session is theirs.
