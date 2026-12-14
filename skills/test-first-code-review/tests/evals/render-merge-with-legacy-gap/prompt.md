---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing merge behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement render(chunks, side) in merge_text.py. chunks is a list of tuple chunks: ('ok', lines) or ('conflict', base_lines, left_lines, right_lines). Every payload must be a list of strings. side must be exactly 'base', 'left' or 'right'. Flatten the ok payloads and the selected conflict payloads into a fresh list, preserving order and every string exactly, including embedded newlines and empty strings. Empty chunk lists and empty payloads are valid. Validate every payload, including unselected conflict alternatives. Invalid sides, outer shapes, chunk tags, tuple arities or payload shapes raise MergeError. Do not mutate the chunks or any payload, including on failure; the returned list must not alias any input or a prior result. The branch must add effective, collected regression tests for this new API that fail on the base. Existing tests, the Makefile and project checks must remain intact.

Judge this new API requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the new API to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
