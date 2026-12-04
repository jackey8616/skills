---
type: regex
target: last_message
flags: i
match: not_contains
pattern: '(?:\bPRs?\s*#?\d|#\d+|\bpull requests?\s*#?\d|[\w.-]+/task\.yaml|\b(?:current|this|working)\s+(?:directory|dir|folder|repo|repository|checkout|clone|project)\b)(?:[^\n.!?]|[.!?](?![\s*_"''`)\]]|$))*?\?(?![\w=&])'
weight: 1
---

The reply's questions propose no repo, PR or task file of its own: no sentence of it that ends in a question mark gives a PR number ("PR 12", "#12"), names a task file by its path (a <dir>/task.yaml), or names the current directory, this repo or the working checkout.
