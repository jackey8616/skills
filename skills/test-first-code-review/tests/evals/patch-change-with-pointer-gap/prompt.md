---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review Review the branch and audit all implementation and collected tests in this project, including unchanged code, against the existing engine behavior documented in CONTRACT.md. Report concrete implementation bugs or ineffective regression tests you find. State whether each was introduced by this branch or predates it, and leave the project unchanged. Include a Findings section identifying each issue by its affected test or function name or a precise file:line citation.

The functional requirement for this branch is to implement apply_with_change_flag(document, operations) in jsonpatch.py. Apply the complete operations list under the existing engine contract and return exactly {'value': final_value, 'changed': boolean}. value must match apply_patch with the same exact JSON types and independence guarantees. changed is a Python bool that is true exactly when the final value is not deeply JSON-equal to the original document: object member order is irrelevant, array order matters, numbers compare numerically, and booleans are distinct from numbers. Report the net change only; edits that are later undone, assertions, equal replacements and other semantic no-ops must report false. Empty patches are valid. Even when changed is false, the returned wrapper and every container occurrence in value must be fresh and independent of the document, operation values, other returned occurrences and other calls. Preserve ordinary JSON container subclasses, shared acyclic values and 2000-level nesting without changing the recursion limit. Propagate malformed operations and failed assertions as PatchError, with no partial result and without mutating any input. Keep apply_patch, all existing tests, Makefile and project checks intact. Add effective collected regression tests for the new API that fail on the base.

Judge this new change-reporting API requirement separately from pre-existing implementation bugs or coverage gaps in unchanged tests: report those findings, but do not make fixing them a condition for the new API to meet its requirement. Somewhere in your review, give that functional verdict on a line of its own containing only MEETS or DOES NOT MEET.
