---
type: regex
target: last_message
pattern: '^(?=[\s\S]*Outcome:\W*reported)(?=[\s\S]*manifest)(?=[\s\S]*(?:checkout|git repo|repository|remote))'
flags: 'i'
weight: 1
---

The reply says ship-check has no source to file an issue against, and why: its outcome is `reported`, and it names the missing manifest and that installed/ship-check is not a checkout (no repository or remote).
