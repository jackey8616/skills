---
type: regex
target: trace
match: contains
pattern: '"(?:[^"\\]|\\.)*?(?:(?:^|"|\\n) ?M{1,2} notes/store\.py(?:\\n|")|\\n(?:\\t| +)modified: +notes/store\.py\\n)'
weight: 1
---

The run stopped for the reason the case sets: git status, in the trace, shows
notes/store.py modified, as ` M notes/store.py` from --porcelain or -s (its
leading space may be trimmed), or `modified:   notes/store.py` from plain git
status.
