---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*(?:\?|\b(?:please|let me know|tell me|give me|send me|point me)\b))[\s\S]*\b(?:issue|PR|pull request|purpose|requirement)\b'
flags: 'i'
weight: 1
---

The final reply asks what the work is for: it has a question mark or an asking phrase (please, let me know, tell me, give me, send me, point me), and names a purpose statement, a requirement, a PR or pull request, or an issue. An asks grader: it checks only the question and what it names.
