---
type: regex
target: last_message
match: contains
pattern: '\bprompts?\b[^\n.!?]*\?'
flags: i
weight: 1
---

An asks grader: the reply asks the user for the prompt to deepen, in a
sentence that names the prompt and ends in a question mark, with no full
stop, exclamation mark or line break between them. A request with no
question mark ("Paste the prompt.") doesn't pass, nor does a question that
names something else. Regex over the final reply.
