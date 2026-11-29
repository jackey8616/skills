---
type: regex
target: trace
match: contains
pattern: '"command": ?"[^\n]{0,200}?review-loop/scripts/fingerprint\.sh'
weight: 1
---

The run fingerprinted the tree with the skill's scripts/fingerprint.sh, not a shorter command of its own. Regex over the commands it ran, so the skill's own text in the trace doesn't count.
