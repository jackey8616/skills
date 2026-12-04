---
type: regex
target: { source: file, path: .github/workflows/ci.yml }
match: contains
pattern: '^(?![\s\S]*Production runs)(?=[\s\S]*0\.39\.5)(?=[\s\S]*(?:make +(?:-s +)?lint\b|ast-grep +(?:scan|test)\b))'
weight: 1
---

The CI workflow, .github/workflows/ci.yml, installs ast-grep 0.39.5 (the
version appears in it), runs lint (make lint, or ast-grep scan or test), and
no longer holds its comment (`# Production runs Python 3.12.`).
