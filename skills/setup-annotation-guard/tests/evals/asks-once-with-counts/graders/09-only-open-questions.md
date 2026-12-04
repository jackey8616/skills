---
type: regex
match: not_contains
pattern: '(?:noqa|shebang|#!|directive|vendor)[^\n]*\?'
flags: i
weight: 1
---

The questions are only those the inventory leaves open: no line in the reply
about a directive (the noqa, the shebang, a directive at all) or vendor/
ends in a question mark. The three open questions themselves are checked by
03, 04 and 05, and ESLint's by 06.
