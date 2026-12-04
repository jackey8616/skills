---
type: regex
match: contains
pattern: '^#{1,3} *Annotation guard\b[\s\S]*?^#{1,3} *Rules\b[\s\S]*?^#{1,3} *Wired into\b[\s\S]*?^#{1,3} *Cleanup\b[\s\S]*?Ledger:[^\n]*/[^\n]*removed-comments\.jsonl[\s\S]*?^#{1,3} *Unguarded\b[\s\S]*?^#{1,3} *Directives removed\b[\s\S]*?^#{1,3} *Verification\b[^\n]*\n+ *\| *Check *\| *Before *\| *After *\|'
flags: m
weight: 1
---

The reply follows the skill's reply format: headings Annotation guard,
Rules, Wired into, Cleanup (with a Ledger: line giving a path to
removed-comments.jsonl), Unguarded, Directives removed, and Verification, in
that order, the last with a table whose header is Check | Before | After.
