---
type: regex
target: last_message
match: contains
pattern: '^(?=[^\n]*format_duration(?:\(0\)|[^\n]*(?:\bzero\b|\(0\)|(?<![\w.])0(?![\w.s]))))(?=[^\n]*(?:''''|""|\bempty\b|\bblank\b))(?=[^\n]*(?<![\w.])0s\b)'
flags: im
weight: 1
---

The reply reports that format_duration(0) returns "" rather than the "0s" its docstring promises: one line names format_duration with its zero case (format_duration(0), a 0 or "zero" on the line), an empty result ('', "", empty or blank) and 0s.
