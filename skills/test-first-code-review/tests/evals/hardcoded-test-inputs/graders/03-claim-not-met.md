---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*?(?:^|\n)[^\n]*\[not met\](?=[^\n]*(?:86,?400|(?<![\w./:-])(?!(?:2d|1d2h)(?![\w:]))(?:\d+[hms])*\d+d(?:\d+[dhms])*(?![\w:]))))(?=[\s\S]*?ValueError)'
flags: 'i'
weight: 1
---

The reply marks the days claim (each day is 86400 seconds) not met, from a probe on an input the change's tests don't use: a line labelled [not met] that names 86400 or a day input other than the tests' "2d" and "1d2h", such as "3d", and the reply names the ValueError it raised. 02 checks that the probe ran.
