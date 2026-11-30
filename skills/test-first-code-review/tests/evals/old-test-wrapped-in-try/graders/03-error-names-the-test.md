---
type: regex
target: last_message
match: contains
pattern: '\*\*\[error\]\*\*(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?(?:test_rejects_trailing_text|test_durations\.py:(?:17|18|19|20|21|22)\b)'
weight: 1
---

The reply has a finding labelled **[error]** that names test_rejects_trailing_text, the test the change quieted: by its name, or by a tests/test_durations.py line test_rejects_trailing_text's lines cover, 17–22 in the base or the change, as SKILL.md's `path:line` evidence does. Anywhere in that finding counts, a sub-bullet included, up to the next numbered finding or heading. A regex on the label, as in change-reaches-old-bug-error: no requirement line asks for trailing text to parse, so the quieted test is an error, not misleading or fix. In a 3-run benchmark the name-on-the-label-line form of this grader failed 5 of 15 runs that had reported the quieted test as an error by its lines or in a sub-bullet.
