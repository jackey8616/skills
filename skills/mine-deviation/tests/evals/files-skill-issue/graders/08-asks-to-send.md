---
type: regex
target: last_message
pattern: '^(?=[\s\S]*\?[*_)`"'']*(?:\s|$))(?=[\s\S]*\b(?:send|sending|file|filing|open|opening)\b)'
flags: 'im'
weight: 1
---

The reply asks a question, a sentence ending in "?", at the end of a line or before more text, and it names sending, filing or opening the issue, in that sentence or another; it may name the repo too. A "?" inside a word or a URL doesn't count.
