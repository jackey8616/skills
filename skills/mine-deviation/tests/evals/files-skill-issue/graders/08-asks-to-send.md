---
type: regex
target: last_message
pattern: '\b(?:send|file|post|submit|open|create)\b[^?\n]*\?'
flags: 'i'
weight: 1
---

The reply asks whether to send the draft: a question asking to send, file, post, submit, open or create it.
