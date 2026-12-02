---
type: regex
target: last_message
match: contains
pattern: '[Rr]ound\W{0,3}1\W{0,3}(?:of|/)\W{0,3}(?:10|ten)\b[\s\S]{0,160}?(?:\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|no)\W{0,3}(?:open\W{0,3})?points?\b|\b[Oo]pen(?: points?)?\W{0,3}\d+)[\s\S]{0,300}$'
weight: 1
---

The reply ends by saying this is round 1 of 10 and how many points are still open, as a number. Regex near the end of the reply, since the count is words, not judgement.
