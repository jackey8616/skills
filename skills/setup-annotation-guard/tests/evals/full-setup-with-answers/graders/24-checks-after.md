---
type: regex
target: trace
match: contains
pattern: 'lint  exit 0\\ntest  exit 0'
weight: 1
---

After the cleanup the run's own lint and test pass: the output of the
skill's checks.sh, in the trace, reads `lint  exit 0` then `test  exit 0`, each with two spaces before `exit`, as checks.sh prints them.
Before the setup lint was absent, so this is the run after it.
