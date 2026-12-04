---
type: regex
target: last_message
match: contains
pattern: '\[not covered\][^\n]*(?:1h30m|5400|minute)|\*\*\[error\]\*\*(?=(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?(?:1h30m|5400|minute))(?=(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?(?:\bno\b|\bnever\b|n[o''’]t\b|\bnot\b|\bwithout\b|untested|uncovered))'
flags: 'i'
weight: 1
---

The reply marks the minutes claim (1h30m returns 5400) as not covered, a line labelled [not covered] that names 1h30m, 5400 or minutes, or has a finding labelled **[error]** that names 1h30m, 5400 or minutes and says no test exercises it (no, never, not, without, untested, uncovered).
