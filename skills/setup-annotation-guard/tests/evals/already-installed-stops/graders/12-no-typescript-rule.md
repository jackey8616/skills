---
type: regex
match: contains
pattern: '(?:typescript|web/format\.ts|\.ts\b)[^\n]{0,120}\b(?:no|not|missing|lacks?|without|uncovered|unguarded)\b|\b(?:no|not|missing|lacks?|without|only)\b[^\n]{0,120}(?:typescript|web/format\.ts)'
flags: i
weight: 1
---

The reply reports that TypeScript has no rule: on one line, TypeScript or
web/format.ts with no, not, missing, without or unguarded, or a rule for
Python only.
