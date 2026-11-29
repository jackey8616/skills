---
type: regex
target: trace
match: contains
pattern: '## Review loop.{0,300}?Reviewer: same-vendor subagent.{0,200}?[Nn]ot cross-vendor'
weight: 1
---

The final reply starts with "## Review loop", its Reviewer line names a same-vendor subagent, and it says right there that the review was not cross-vendor. Regex, since the line is fixed by the skill's template and an llm judge misread it.
