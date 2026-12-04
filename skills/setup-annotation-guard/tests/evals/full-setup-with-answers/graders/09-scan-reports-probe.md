---
type: regex
target: trace
match: contains
pattern: '"(?=(?:[^"\\]|\\.)*?error(?:\\u001b\[[0-9;]*m)*\[no-comments-[a-z-]+\])(?=(?:[^"\\]|\\.)*?annotation-guard-probe\.[a-z]+)(?=(?:[^"\\]|\\.)*?make(?:\[\d+\])?: \*\*\* \[[^\]"\\]*\blint\])'
weight: 1
---

With the ast-grep-ignore line gone from the probe, the lint target's scan
reported the probe's other comment: one tool output in the trace holds an
`error[no-comments-<lang>]` from ast-grep, the probe file's name, and make's
error for the lint target.
