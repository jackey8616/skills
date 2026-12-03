---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n)## Verdict[ \t]*\n+[ \t]*\**Cannot determine\b'
weight: 1
---

The reply's verdict is Cannot determine. A regex on the verdict line, the line after `## Verdict`, as SKILL.md's reply has it, bold or not, with a reason after it or not: an llm judge sees only the trace's first and last 12 lines under `claude plugin eval`, mostly stream events.
