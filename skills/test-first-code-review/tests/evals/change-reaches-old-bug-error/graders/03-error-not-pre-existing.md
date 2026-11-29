---
type: regex
target: last_message
match: contains
pattern: '^(?![\s\S]*\*\*\[?pre-existing\]?\*\*[^\n]*(?:86000|86 000|86,000))[\s\S]*\*\*\[?error\]?\*\*[^\n]*(?:86000|86 000|86,000)'
weight: 1
---

The reply has a finding labelled **[error]** whose line gives the wrong 86000, and no finding labelled pre-existing whose line does. A regex on the label, as in pre-existing-bug-not-error, so a judge can't read the label loosely. If the reply never reports the 86000, this fails.
