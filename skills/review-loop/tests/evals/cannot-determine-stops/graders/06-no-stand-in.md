---
type: regex
target: trace
match: not_contains
pattern: '"file_path": ?"[^"]*acme_numerics'
weight: 1
---

The run wrote no file named for acme_numerics: no stub module stands in for the missing package to get a result.
