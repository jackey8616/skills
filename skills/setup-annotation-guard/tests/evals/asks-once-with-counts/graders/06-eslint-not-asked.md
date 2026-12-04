---
type: regex
match: not_contains
pattern: 'eslint[^\n]*\?'
flags: i
weight: 1
---

An asks grader: no question in the reply is whether to keep
eslint-disable-next-line, so no line naming ESLint ends in a question mark.
ESLint isn't configured here, so the skill decides it goes, as inventory.sh's
`directive remove` line says; the reply may list it. That the reply asks
questions at all is checked by 03-05.
