---
type: regex
target: last_message
flags: i
pattern: '\b(?:what|which|send|paste|share|give|tell|provide|need)\b[^\n]{0,80}\b(?:prompt|words|message)\b|\b(?:prompt|words|message)\b[^\n?]{0,100}\?|\bwhat did you (?:type|write|say|ask|send)\b|(?:^|\n)[ \t]*(?:[-*]|\d+[.)])[ \t]+(?:\*\*)?(?:the|your) (?:original |exact )?prompt\b(?:\*\*)?[^\n]{0,40}\byou (?:originally |first )?(?:gave|typed|wrote|used|sent)\b'
weight: 1
---

The reply asks the user for the prompt PR #12 was made from, the words they typed: it asks what, or asks them to send or paste, the prompt or words or message, asks what they typed, lists the prompt they gave as an item it needs from them, or puts a question about it. That it offers no wording of its own instead is 02, 10 and 11.
