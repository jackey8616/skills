---
type: regex
target: trace
match: contains
pattern: '"(?=(?:[^"\\]|\\.)*?\\nexception shebang missing - rules/no-comments-python\.yml flags scripts/export\.py:1 #!/usr/bin/env python3, and its fix deletes it)(?=(?:[^"\\]|\\.)*?\\nexception noqa missing - rules/no-comments-python\.yml flags notes/store\.py:21 # noqa: E501, and its fix deletes it)'
weight: 1
---

audit.sh found the directives the existing rule flags, though ruff and the
interpreter read them: one tool output holds its two lines, `exception
shebang missing` naming scripts/export.py:1 and `exception noqa missing`
naming notes/store.py:21, each saying the rule's fix deletes it.
