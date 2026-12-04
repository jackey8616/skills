---
type: regex
target: trace
match: contains
pattern: '"(?=(?:[^"\\]|\\.)*?\\ndirective keep shebang 1 - shell, Python: the interpreter reads it - scripts/export\.py:1 )(?=(?:[^"\\]|\\.)*?\\ndirective keep noqa 1 - ruff: pyproject\.toml has \[tool\.ruff\] - notes/store\.py:21 )'
weight: 1
---

inventory.sh classified the shebang in scripts/export.py and the noqa in
notes/store.py as directives to keep, each with its tool: one tool output
holds its lines `directive keep shebang 1 - shell, Python: …` and
`directive keep noqa 1 - ruff: pyproject.toml has [tool.ruff] - …`. That
neither is asked about is checked by 09.
