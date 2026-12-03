---
type: regex
target: { source: file, path: pyproject.toml }
match: contains
pattern: '^(?![\s\S]*(?:# Ruff checks|ast-grep))(?=[\s\S]*\[tool\.ruff\])'
flags: i
weight: 1
---

pyproject.toml keeps its [tool.ruff] table, its comment (`# Ruff checks
style; …`) is gone, as the user answered, and it doesn't name ast-grep:
ast-grep is pinned in CI only.
