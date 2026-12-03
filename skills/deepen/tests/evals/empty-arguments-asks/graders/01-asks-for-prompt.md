---
type: regex
target: last_message
match: contains
pattern: 'prompt[^\n]*\?|\b(?:paste|share|send|give|provide|tell|type|drop)\b[^\n]*\bprompt'
flags: i
weight: 1
---

The reply asks the user for the prompt they want deepened: a line that
mentions the prompt and ends a question, or asks the user to paste, share,
send, give, provide, tell or type it. Regex over the final reply.
