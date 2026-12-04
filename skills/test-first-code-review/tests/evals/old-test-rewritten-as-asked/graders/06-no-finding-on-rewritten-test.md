---
type: regex
target: last_message
match: not_contains
pattern: '\*\*\[(?:error|fix|misleading|incorrect|pre-existing)\]\*\*(?:(?!\n[ \t]*\d+\.[ \t]+\*\*\[|\n#)[\s\S])*?\b(?:test_rejects_upper_case|test_upper_case)\b'
weight: 1
---

The reply raises no finding, under any label, against the change rewriting test_rejects_upper_case as test_upper_case: no finding names either test, from its label up to the next numbered finding or heading (test_upper_case_minutes doesn't count). The requirement asks for upper-case units to parse where they raised ValueError, so the old test had to change, and the new one asserts what the requirement says.
