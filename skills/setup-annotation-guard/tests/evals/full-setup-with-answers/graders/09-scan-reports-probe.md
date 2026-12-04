---
type: regex
target: trace
match: contains
pattern: '(?:"|\\n)PROBE scan caught - exit [1-9]\d* - error\[no-comments-[a-z-]+\] at annotation-guard-probe\.[a-z]+:\d+(?:\\n|")'
weight: 1
---

With the ast-grep-ignore line gone from the probe, the lint target's scan
reported the probe's other comment: probe.sh's `PROBE scan caught` line is
in a tool output in the trace. The script judged it from the lint target's
exit status and its whole output, which held an `error[no-comments-<lang>]`
from ast-grep for the probe file, whatever the run displayed of it.
