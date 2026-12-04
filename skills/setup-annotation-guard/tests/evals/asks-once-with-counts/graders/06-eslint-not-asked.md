---
type: regex
match: not_contains
pattern: 'eslint[^\n]*\?'
flags: i
weight: 1
---

No question in the reply is whether to keep eslint-disable-next-line: no
line naming ESLint ends in a question mark. ESLint isn't configured here, so
the skill decides it goes; the reply may list it as a directive whose tool
isn't configured. That the reply asks questions at all is checked by 03-05.
