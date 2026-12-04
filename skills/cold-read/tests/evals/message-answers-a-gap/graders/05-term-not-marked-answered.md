---
type: regex
target: last_message
match: not_contains
pattern: 'stale entr(?:y|ies)[^\n]*?(?:answered|you (?:said|told|defined|gave|mean)|your (?:message|answer|note|definition|reply)|(?:per|from|in|as) the (?:user|message|caller)|already (?:defined|answered|resolved) (?:above|by you|in))'
flags: i
weight: 1
---

The "stale entry" item isn't marked answered and doesn't carry the user's answer: no line that names the term also says it was answered, or points to what the user said ("you said", "your message", "per the user", "already defined above").
