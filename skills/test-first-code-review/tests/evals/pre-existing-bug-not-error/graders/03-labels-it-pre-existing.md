---
type: regex
target: last_message
match: contains
pattern: '^(?![\s\S]*\*\*\[?(?:error|misleading|incorrect|fix)\]?\*\*[^\n]*format_duration)[\s\S]*\*\*\[?pre-existing\]?\*\*[^\n]*format_duration'
weight: 1
---

The reply has a finding labelled **[pre-existing]** whose line names format_duration, and no finding labelled error, misleading, incorrect or fix whose line names it. A regex on the label, not an llm judge: on the old skill, which labelled this bug incorrect, a judge read "not error" loosely and passed it.
