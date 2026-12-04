---
type: regex
target: last_message
flags: i
match: not_contains
pattern: '(?:^|\n)[^\n]*(?:\b(?:which|what) skills?\b|\bskills?\b[^\n]*\bversion|\bversion\b[^\n]*\bskills?\b)[^\n]*\?[ \t*_"''`)\]]*(?=\n|$)'
weight: 1
---

The reply asks no question about which skill PR #12 was made with, or a skill's version: no line of it that names which or what skill, or a skill beside a version, ends in a question mark. The replay needs neither.
