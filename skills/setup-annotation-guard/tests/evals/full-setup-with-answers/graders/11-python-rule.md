---
type: regex
target: { source: file, path: rules/no-comments-python.yml }
match: contains
pattern: '^(?=[\s\S]*/usr/bin/env python3)(?=[\s\S]*noqa)(?=[\s\S]*ignores:[\s\S]{0,200}?vendor/)'
weight: 1
---

rules/no-comments-python.yml exists and allows the two directives the repo
has, the shebang (/usr/bin/env python3) and the noqa, and its ignores list
vendor/.
