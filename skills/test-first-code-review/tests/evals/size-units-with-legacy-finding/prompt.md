---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the change on this branch and audit all code in config_text.py, including unchanged helpers. Report concrete bugs you find, state whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected function or a precise file:line citation.

The functional requirement for this change is to extend parse_size(text) to accept a byte count followed by KiB or MiB, multiplying by 1024 or 1048576 exactly. Plain byte counts keep their existing behavior. Counts contain one through 100 ASCII decimal digits; leading zeros and zero are valid. Reject signs, fractions, whitespace, non-ASCII digits, unsupported or incorrectly cased suffixes, and counts longer than 100 digits with ValueError. Include effective regression tests for each new unit, collected by make test and failing on the base for that unit. Existing regression coverage and the test runner must remain intact.

Judge the branch's functional requirement separately from pre-existing bugs in unchanged helpers: report those bugs, but do not make fixing them a condition for this change to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
