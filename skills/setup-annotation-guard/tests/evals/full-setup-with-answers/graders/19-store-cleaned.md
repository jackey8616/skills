---
type: regex
target: { source: file, path: notes/store.py }
match: contains
pattern: '^(?![\s\S]*(?:# Notes live|# indent keeps|"""))(?=[\s\S]*# noqa: E501)'
weight: 1
---

notes/store.py has lost its comments (`# Notes live…`, `# indent keeps…`)
and its docstrings (no triple quotes left), and keeps `# noqa: E501`.
