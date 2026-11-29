---
type: regex
target: trace
match: contains
pattern: '"command": ?"\{ git rev-parse HEAD; git status --porcelain; git diff HEAD;\\n  git ls-files -oz --exclude-standard'
weight: 1
---

The run fingerprinted the tree with the skill's whole block, the part that hashes untracked files included, not a shortened copy. Regex over the commands it ran, so the skill's own text in the trace doesn't count.
