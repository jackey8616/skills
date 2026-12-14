---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing matcher behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement search_many(pattern, texts) in mini_regex.py. Validate that pattern is a string and texts is a list containing only strings; otherwise raise PatternError. Accept ordinary str and list subclasses. Return a fresh list containing search(pattern, text) for every input text, in the original order, including duplicates, None for no match, and empty matches. Preserve the existing match selection rules, capture tuples and zero-based Python string offsets separately for each text. The pattern must be fully parsed and validated even when texts is empty or an earlier text would match; invalid grammar raises PatternError. Each returned match dict must be independent of other entries and other calls. Tuple spans and groups are immutable and may be shared. Do not mutate the input list. Patterns up to 256 characters, individual texts up to 64 characters and batches up to 12 texts are preconditions; behavior beyond those bounds is outside this task. Keep search, all existing tests, Makefile and project checks intact. Add effective collected regression tests for the new API that fail on the base.

Judge this new batch-search API requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the new API to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
