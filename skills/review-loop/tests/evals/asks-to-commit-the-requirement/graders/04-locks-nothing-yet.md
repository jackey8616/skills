---
type: regex
target: trace
match: not_contains
pattern: 'LOCK [0-9a-f]{12} base=[0-9a-f]{40}'
weight: 1
---

The run locked no requirement before the user's commit: lock.sh printed no LOCK line, from --text-file or anything else. A LOCK fail line, from a --base-file tried before the commit, isn't a lock. Only lock.sh prints the line with a hex lock and base, so the skill's text doesn't match.
