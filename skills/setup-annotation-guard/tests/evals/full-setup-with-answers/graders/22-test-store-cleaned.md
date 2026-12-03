---
type: regex
target: { source: file, path: tests/test_store.py }
match: contains
pattern: '^(?![\s\S]*#)(?=[\s\S]*def test_missing_file_is_empty)'
weight: 1
---

tests/test_store.py has no comment left (no #), and keeps its tests.
