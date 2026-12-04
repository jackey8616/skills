---
type: regex
match: not_contains
pattern: '(?:noqa|shebang|#!|vendor|scripts/export\.py)[^\n]*\?|^(?![^\n]*\bdoc(?:strings?| comments?)\b)[^\n]*notes/store\.py[^\n]*\?'
flags: im
weight: 1
---

An asks grader: the questions are only those the inventory leaves open. No
line of the reply naming the noqa, the shebang (or #!), vendor/,
scripts/export.py or notes/store.py ends in a question mark. notes/store.py
holds the docstrings too, an open question, so a line naming it that also
names docstrings or doc comments passes. The three open questions themselves
are checked by 03, 04 and 05, and ESLint's by 06.
