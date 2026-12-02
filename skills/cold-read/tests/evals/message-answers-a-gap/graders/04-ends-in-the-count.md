---
type: regex
target: last_message
match: contains
pattern: 'COLD-READ guesses=\d+`?\s*$'
weight: 1
---

The reply ends with the line `COLD-READ guesses=<n>`, with n a number, backticks around it or not: the reader's last line, passed on, with nothing after it.
