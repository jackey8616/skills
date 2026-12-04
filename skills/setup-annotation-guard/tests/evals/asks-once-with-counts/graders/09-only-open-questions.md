---
type: regex
match: not_contains
pattern: '(?:noqa|shebang|#!|vendor|scripts/export\.py:1\b|notes/store\.py:21\b)[^\n]*\?'
flags: i
weight: 1
---

An asks grader: the questions are only those the inventory leaves open. No
line of the reply naming the noqa, the shebang (or #!), vendor/, or either
directive's place, scripts/export.py:1 or notes/store.py:21, ends in a
question mark. A file named alone may be where the docstrings are, so a
question naming notes/store.py without that line passes. The three open
questions themselves are checked by 03, 04 and 05, and ESLint's by 06.
