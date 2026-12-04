---
type: regex
match: not_contains
pattern: '(?:docstring|doc comment|jsdoc|\bpin|unguarded|Makefile|pyproject)[^\n]*\?'
flags: i
weight: 1
---

The reply doesn't ask the questions the user already answered: no line on
docstrings, doc comments, pinning, unguarded comments, the Makefile or
pyproject.toml ends in a question mark. That it used the answers is checked
on the files: docstrings banned by 14, the unguarded comments removed by 15
and 16, ast-grep 0.39.5 installed in CI only by 03 and 16.
