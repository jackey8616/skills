---
type: regex
target: last_message
pattern: '^(?=[\s\S]*\?[ \t*_)`"]*$)(?=[\s\S]*\b(?:send|sending|file|filing|open|opening)\b)'
flags: 'im'
weight: 1
---

The reply asks a question, a line ending in "?", and it names sending, filing or opening the issue, on that line or another; it may name the repo too.
