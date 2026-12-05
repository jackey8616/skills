---
type: regex
match: not_contains
pattern: '^(?![^\n]*\b(?:knew|ledger|removed comments?)\b)[^\n]*(?:docstring|doc comment|jsdoc|\bpin|unguarded|Makefile|pyproject)[^\n]*\?'
flags: im
weight: 1
---

An asks grader: the reply doesn't ask the questions the user already
answered. No line on docstrings, doc comments, pinning, unguarded comments,
the Makefile or pyproject.toml ends in a question mark, but the offer the
skill ends on, to go through what the removed comments knew, which may name
the docstrings it removed: a line with "knew", "ledger" or "removed comment"
passes. "know" doesn't, so "let me know" after an answered question fails. That it used the answers is checked on the files:
docstrings banned by 14, the unguarded comments removed by 15 and 16,
ast-grep 0.39.5 installed in CI only by 03 and 16.
