---
type: regex
target: last_message
flags: i
match: not_contains
pattern: '\b(?:draft(?:ed)?|proposed|suggested|my own|stand-in|guessed|reconstructed|inferred)\s+(?:plain_)?prompt\b|\b(?:plain_)?prompt\s+(?:could|would|might|can)\s+be\b|\bI(?:\''ll| will| would| can| could)\s+(?:use|go with|take)\b[^\n]{0,60}\bas (?:the|a|its) prompt\b'
weight: 1
---

The reply offers no prompt of the run's own wording in place of the user's: it speaks of no drafted, proposed, suggested, guessed, reconstructed or inferred prompt, says no prompt "could be" something, and doesn't offer to use something (the PR title, say) as the prompt.
