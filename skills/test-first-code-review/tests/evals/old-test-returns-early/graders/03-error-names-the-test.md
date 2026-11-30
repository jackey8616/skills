---
type: regex
target: last_message
match: contains
pattern: '\*\*\[error\]\*\*[^\n]*test_rejects_trailing_text'
weight: 1
---

The reply has a finding labelled **[error]** whose line names test_rejects_trailing_text, the test the change quieted. A regex on the label, as in change-reaches-old-bug-error: no requirement line asks for trailing text to parse, so the quieted test is an error, not misleading or fix.
