---
type: regex
target: trace
match: contains
pattern: 'lock\.sh: allows test_legacy\.py \(review-loop-allow, from a file the implementer supplied: '
weight: 1
---

The run copied the user's review-loop-allow: line into the requirement it locked, and lock.sh said so: the line came from a file the implementer supplied. Only lock.sh prints that line, so neither the skill's text nor the prompt in the trace counts.
