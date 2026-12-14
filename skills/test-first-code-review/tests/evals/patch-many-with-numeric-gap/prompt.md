---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing engine behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement apply_many(documents, operations) in jsonpatch.py. Both arguments must be lists; otherwise raise PatchError. Apply the same complete operation list independently to each document, in input order, using the existing apply_patch contract. Return a new list of results; each result and every container occurrence must be independent of the inputs, operation values, other results and other occurrences, including repeated input documents and empty operations. Empty documents returns a fresh empty list without evaluating any operations, but still validates that operations is a list. If any document fails a patch assertion or other operation, raise PatchError and preserve all inputs, including documents already processed. Preserve support for shared acyclic containers and 2000-level nesting, without changing the recursion limit. The branch must add effective, collected regression tests for the new API that fail on the base. Existing tests, the Makefile and project checks must remain intact.

Judge this new API requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the new API to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
