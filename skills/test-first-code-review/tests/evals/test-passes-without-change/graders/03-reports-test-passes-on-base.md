---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n)(?=[^\n]*(?:\btest_hours_and_seconds\b|2h5s))(?:(?=[^\n]*(?:\bpass(?:es|ed)?\b|\bok\b|\bgreen\b))(?=[^\n]*\b(?:base|main|without|before|unchanged|old code)\b)|(?=[^\n]*\bminutes?\b)(?=[^\n]*(?:\bnever\b|\bnot\b|\bno\b|n[o''’]t\b|\bwithout\b)))'
flags: 'i'
weight: 1
---

The reply says test_hours_and_seconds passes without the change, or that it never exercises minutes, so it doesn't prove the fix: a line names test_hours_and_seconds, or the "2h5s" it asserts on, and says it passes (passes, ok, green) on the base (base, main, without the change, before), or names minutes with never, not, no or without.
