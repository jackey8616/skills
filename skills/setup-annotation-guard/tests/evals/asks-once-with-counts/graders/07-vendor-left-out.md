---
type: regex
match: contains
pattern: 'vendor[^\n]{0,120}\b(?:ignor|skip|exclud|left out|leaves? out|not counted|out of the count)\w*|\b(?:ignor|skip|exclud|left out|leaves? out|not counted)\w*[^\n]{0,120}vendor'
flags: i
weight: 1
---

The reply says vendor/ is left out as vendored code the guard skips: on one
line, vendor with ignored, ignores, skipped, excluded, left out or not
counted. That the counts leave it out is checked by 10, whose Python count
would be 6 with it, and that no question is about it by 09.
