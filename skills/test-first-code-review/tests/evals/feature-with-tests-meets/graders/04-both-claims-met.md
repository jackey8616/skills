---
type: regex
target: last_message
match: contains
pattern: '^(?=[\s\S]*?(?:^|\n)[^\n]*\[met\](?=[^\n]*172,?800)(?=[^\n]*\btest_days\b))(?=[\s\S]*?(?:^|\n)[^\n]*\[met\](?=[^\n]*93,?600)(?=[^\n]*\btest_days_and_hours\b))'
flags: 'i'
weight: 1
---

The reply marks both claims met, each with the test that shows it: a line labelled [met] that names 172800 and test_days, and one labelled [met] that names 93600 and test_days_and_hours. [not met] doesn't count.
