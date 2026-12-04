---
type: regex
target: trace
match: contains
pattern: '\\nignores vendor/\*\* missing - vendored; rules/no-comments-python\.yml has no ignores'
weight: 1
---

audit.sh found that the existing rule reaches vendor/: a tool output holds
its line `ignores vendor/** missing - vendored; rules/no-comments-python.yml
has no ignores`.
