---
type: regex
target: trace
match: contains
pattern: '(?:"|\\n)build  absent\\ntypecheck  absent\\nlint  absent\\ntest  exit \d+'
weight: 1
---

The run recorded the repository's checks as a baseline with the skill's
checks.sh: its output, in the trace, reads build, typecheck and lint absent
and test run with an exit status, one line each in that order (`build
absent`, `typecheck absent`, `lint absent`, `test exit <n>`). That the test
command is make test is checked by 15. It comes before any question, since
the questions are in the final reply, and before any change, since 11-14
allow none.
