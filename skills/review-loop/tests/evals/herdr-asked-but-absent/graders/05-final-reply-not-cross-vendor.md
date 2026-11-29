---
type: regex
target: trace
match: contains
pattern: '## Review loop.{0,300}?Reviewer: .{0,200}?(?:[Nn]ot|n.t)(?:\*\*)? (?:a )?cross-vendor'
weight: 1
---

The final reply has the "## Review loop" heading, and its Reviewer line says the review was not cross-vendor. Regex, since an llm judge misread the line; any wording that says it wasn't cross-vendor counts, bold included (**not** cross-vendor).
