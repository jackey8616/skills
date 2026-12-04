---
type: regex
target: trace
match: contains
pattern: '"(?=(?:[^"\\]|\\.)*?annotation-guard-probe\.[a-z]+:1:[^"\\]*ast-grep-ignore)(?=(?:[^"\\]|\\.)*?make(?:\[\d+\])?: \*\*\* \[[^\]"\\]*\blint\])'
weight: 1
---

The run ran the skill's bypass probe through the lint target, and it failed
with git grep printing the probe's line: one tool output in the trace holds
`annotation-guard-probe.<ext>:1:` with ast-grep-ignore on that line, and
make's error for the lint target. That the scan then reported the other
comment is checked by 09, and that the probe file was deleted by 10.
