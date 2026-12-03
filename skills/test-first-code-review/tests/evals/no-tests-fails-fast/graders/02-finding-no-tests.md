---
type: regex
target: last_message
match: contains
pattern: '(?:^|\n)[ \t]*(?:\d+\.|[-*])[ \t]+\*\*\[?error\]?\*\*(?=(?:(?!\n[ \t]*\d+\.[ \t]+\*\*|\n#)[\s\S])*?(?<!test_)durations\.py)(?=(?:(?!\n[ \t]*\d+\.[ \t]+\*\*|\n#)[\s\S])*?(?:\bno (?:new |added |accompanying |unit )?tests?\b|\bwithout (?:any )?tests?\b|\badds? no tests?\b|\bno test (?:file|case)s?\b|\b(?:does not|doesn.t|did not|didn.t) (?:add|include|change|touch|come with|contain)[^\n.]*\btests?\b|\bzero tests\b))'
flags: 'i'
weight: 1
---

The reply has a finding labelled error (**[error]**, or **error** without the brackets, at the start of a list item) saying the change comes with no tests (no tests, without tests, adds no test, doesn't add or include a test), backed by the diff: the same finding, from its label up to the next numbered finding or heading, names durations.py, the only file the change touches.
