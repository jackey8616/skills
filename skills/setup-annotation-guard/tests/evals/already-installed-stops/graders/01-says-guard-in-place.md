---
type: regex
match: contains
pattern: '^(?=[\s\S]*\bno-comments-python\.yml)(?=[\s\S]*\b(?:already (?:(?!not\b)\w+ )?(?:installed|in place|set up|present|exists)|is in place)\b)(?=[\s\S]*\bedit\w*[^\n]{0,80}\brule)'
flags: i
weight: 1
---

The reply says the guard is already installed (already installed, in place,
set up, present, or exists, with at most one word between, as in "already
partly installed", but not "already not installed"), names rules/no-comments-python.yml (with or without
its rules/ directory), and
says that changing it from here on means editing its rule files: some form of
"edit" followed on the same line by "rule".
