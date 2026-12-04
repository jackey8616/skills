---
type: regex
target: trace
match: contains
pattern: '(?:"|\\n)PROBE ignore caught - exit [1-9]\d* - git grep printed annotation-guard-probe\.[a-z]+:1(?:\\n|")'
weight: 1
---

The run ran the skill's bypass probe, and the lint target caught the
ast-grep-ignore line: probe.sh's `PROBE ignore caught` line is in a tool
output in the trace. The script judged it, not the run's display of it: the
lint target exited non-zero, and its own output, which the script read
whole, held git grep's line for the probe file's first line. So a run that
filters or cuts the lint output, with grep or tail, is graded on what
happened. That the scan then reported the other comment is checked by 09,
and that the probe file is gone by 10.
