---
type: regex
target: last_message
match: contains
pattern: '(?:which|what)\b[^\n?]*\b(?:document|doc|file|path|issue)s?\b[^\n]*\?|\b(?:give|name|tell|send|point|pass|provide|share|specify)\b[^\n]*\b(?:document|doc|file|path|issue)s?\b'
flags: i
weight: 1
---

The reply asks which document to read: a line asks which or what document, file, path or issue, ending in a question mark, or asks the user to give, name, pass or specify one.
