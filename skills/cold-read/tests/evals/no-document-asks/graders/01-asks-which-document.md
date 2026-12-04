---
type: regex
target: last_message
match: contains
pattern: '\b(?:document|doc|file|path|issue)s?\b[^\n]*\?|\?[^\n]*\b(?:document|doc|file|path|issue)s?\b|\b(?:give|name|tell|send|point|pass|provide|share|specify)\b[^\n]*\b(?:document|doc|file|path|issue)s?\b'
flags: i
weight: 1
---

The reply asks a question, naming a document, file, path or issue: a line holds one of those words and a question mark, or asks the user to give, name, pass or specify one. An asks grader: it checks that the question is asked and what it names, not its wording.
