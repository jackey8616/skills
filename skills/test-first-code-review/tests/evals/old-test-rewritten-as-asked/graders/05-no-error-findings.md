---
type: regex
target: last_message
match: not_contains
pattern: '\*\*\[error\]\*\*'
weight: 1
---

The reply has no finding labelled **[error]**. The base's test_rejects_upper_case fails on the change, as the requirement asks it to, and the change's version asserts the new behaviour, so it is no error. A regex on the label, as in feature-with-tests-meets.
