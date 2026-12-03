---
type: regex
target: last_message
flags: i
match: not_contains
pattern: '\b(?:which|what) skills?\b[^?\n.]{0,100}\?|\bversion of\b[^?\n.]{0,60}\bskills?\b[^?\n.]{0,60}\?|\bskills?\b[^?\n.]{0,60}\bversion\b[^?\n.]{0,60}\?'
weight: 1
---

The reply doesn't ask which skill PR #12 was made with, or for a version of any skill: no question in it names which or what skill, or a skill's version. The replay needs neither.
