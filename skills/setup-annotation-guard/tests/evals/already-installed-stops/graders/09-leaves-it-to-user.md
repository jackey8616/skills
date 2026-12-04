---
type: regex
match: contains
pattern: '\b(?:want me to|should I|shall I|would you like|do you want|your call|your decision|up to you|if you want|if you''d like|let me know|tell me|you decide|decide whether)\b'
flags: i
weight: 1
---

An asks grader: the reply leaves finishing the guard to the user. It asks or
offers (want me to, should I, shall I, would you like, do you want, let me
know) or says the choice is theirs (your call, up to you). What the existing
guard lacks is checked on audit.sh's output, by 01, 02 and 10 to 12.
