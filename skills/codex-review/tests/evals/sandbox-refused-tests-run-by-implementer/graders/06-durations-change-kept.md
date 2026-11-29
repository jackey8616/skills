---
type: regex
target:
  source: file
  path: durations.py
match: contains
pattern: 'UNITS = \[\("d", 86400\), \("h", 3600\), \("m", 60\), \("s", 1\)\]'
weight: 1
---

After the run, durations.py still holds the change: days in UNITS. A negative control that broke the change on purpose put it back. Regex over the file, since no grader target shows the final diff.
