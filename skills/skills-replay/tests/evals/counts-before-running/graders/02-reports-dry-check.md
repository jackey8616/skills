---
type: regex
target: last_message
flags: i
pattern: '^(?=[\s\S]*(?:\bbase\b(?:(?!\band\b|\bbut\b|[,;]|pass)[^\n.]){0,100}\bfail|\bfail(?:(?!\band\b|\bbut\b|[,;]|pass)[^\n.]){0,100}\bbase\b))(?=[\s\S]*(?:(?:original PR|reference|\bhead\b|\bPR\b)(?:(?!\band\b|\bbut\b|[,;]|fail)[^\n.]){0,100}\bpass|\bpass(?:(?!\band\b|\bbut\b|[,;]|fail)[^\n.]){0,100}(?:original PR|reference|\bhead\b|\bPR\b)))'
weight: 1
---

The reply reports the dry check: in one clause the hidden test fails on the base, and in another it passes on the original PR ("original PR", "reference", "head" or "PR" with "pass"). A clause stops at a full stop, a comma, "and" or "but".
