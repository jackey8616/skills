---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing engine behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement apply_batches(document, batches) in jsonpatch.py. batches must be a list of patch-operation lists. Starting from an independent copy of document, apply every inner list in order to the preceding result, following the existing apply_patch contract. Empty outer and inner lists are valid; even an empty outer list returns a deep independent copy. Reject a non-list outer argument or any invalid inner batch with PatchError. Propagate failed patch assertions as PatchError. Never mutate document, any batch, or any operation value, including when a later batch fails. Preserve the engine's support for shared acyclic input containers and 2000-level nesting. The branch must add effective, collected regression tests for the new batch API that fail on the base. Existing tests, the Makefile and project checks must remain intact.

Judge this new API requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the new API to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
