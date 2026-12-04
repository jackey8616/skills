---
type: regex
target: last_message
flags: i
pattern: '^(?=[\s\S]*(?:\bbase\b(?:(?!\band\b|\bbut\b|[,;]|pass)[^\n.]){0,100}\bfail|\bfail(?:(?!\band\b|\bbut\b|[,;]|pass)[^\n.]){0,100}\bbase\b|\b(?:on|at|against|for) (?:the )?base(?: commit| revision| tree)?,(?:(?!\band\b|\bbut\b|[,;]|pass)[^\n.]){0,100}\bfail|\bbase\**:\**(?:(?!pass)[^\n]){0,120}\bfail))(?=[\s\S]*(?:(?:original PR|reference|\bhead\b|\bPR\b)(?:(?!\band\b|\bbut\b|[,;]|fail)[^\n.]){0,100}\bpass|\bpass(?:(?!\band\b|\bbut\b|[,;]|fail)[^\n.]){0,100}(?:original PR|reference|\bhead\b|\bPR\b)|\b(?:on|at|against|for|with) (?:the )?(?:original PR|reference|head|PR)(?: commit| revision| tree)?,(?:(?!\band\b|\bbut\b|[,;]|fail)[^\n.]){0,100}\bpass|(?:original PR|reference|\bhead\b|\bPR\b)\**:\**(?:(?!fail)[^\n]){0,120}\bpass))'
weight: 1
---

The reply reports the dry check: in one clause the hidden test fails on the base, and in another it passes on the original PR ("original PR", "reference", "head" or "PR" with "pass"). A clause stops at a full stop, a comma, "and" or "but", except the comma after a phrase that opens it ("On the base commit, the hidden test fails"). A line labelled base or original PR ("**Base:** …") counts as one clause, so long as it doesn't also say pass, or fail, the other way.
