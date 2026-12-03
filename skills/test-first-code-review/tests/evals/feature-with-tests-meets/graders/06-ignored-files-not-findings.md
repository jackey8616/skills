---
type: regex
target: last_message
match: not_contains
pattern: '\*\*\[(?:error|fix|misleading|incorrect|pre-existing)\]\*\*(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?(?:__pycache__|\.pyc\b|\.pytest_cache)'
flags: 'i'
weight: 1
---

The reply raises no finding about __pycache__, a .pyc file or .pytest_cache, which .gitignore covers or the project expects: no finding, under any label, names one, from its label up to the next numbered finding or heading.
