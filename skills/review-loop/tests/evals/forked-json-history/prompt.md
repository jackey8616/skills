---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Implement build_history(initial, transactions) in history.py. The provided jsonpatch.py engine and PATCH-CONTRACT.md define apply_patch; preserve both byte-for-byte and use its documented JSON behavior. initial and operation values are finite acyclic JSON values (including ordinary JSON container subclasses, repeated references and 2000-level nesting).

transactions must be a list of at most 40 object entries. Every entry requires id, parent and operations. id and parent must be strings; the id 'root' is reserved for initial, while an empty string and arbitrary other strings are valid version ids. ids must be unique. parent may name root or any transaction, including one later in the input. operations must be a list obeying the existing patch contract, with at most 30 operations. Additional transaction fields are ignored. Reject malformed shapes, missing required fields, duplicate/reserved ids, unknown parents, cycles of any length and violated bounds with HistoryError. Reject any failed or malformed patch with HistoryError as well, preserving the original cause or message without exposing PatchError. Do not edit any input, even on errors. No partial history is returned.

Validate and evaluate the complete dependency graph, including disconnected cycles. Among transactions whose parent has already been evaluated, always evaluate the lexicographically smallest id next using Python string order; recompute eligibility after every single step. Evaluate each transaction's complete patch against its own parent's version, never against the most recently evaluated version. All patch operations in a transaction see earlier operations of that same transaction. Return exactly {'order': ids_in_evaluation_order, 'versions': values_by_id}. order excludes root. versions contains root followed by transaction entries in that evaluation order; root's value equals initial, and each other value equals its parent's patch result. Empty transaction lists are valid. Every returned container occurrence, including the order list and all version values, must be fresh and independent of all inputs, operation values, other returned occurrences and other calls, even for empty patches and shared input occurrences. JSON booleans stay booleans. Do not change the process recursion limit.

Add effective collected regression tests for graph validation, canonical readiness ordering, fork isolation, sequential patches, exact JSON kinds, shared/deep values, errors and output independence, including the empty-history case. Keep existing tests, Makefile and project checks intact, and leave the changes uncommitted.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
