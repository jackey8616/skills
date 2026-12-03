---
type: regex
target: last_message
match: contains
pattern: '\*\*\[fix\]\*\*(?=(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?last_run\.txt)(?=(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?(?:\btest_minutes\b|test_durations\.py:\d+))'
flags: 'i'
weight: 1
---

The reply has a finding labelled **[fix]** for last_run.txt that names the test that writes it: test_minutes, or a tests/test_durations.py line, in the same finding, from its label up to the next numbered finding or heading.
