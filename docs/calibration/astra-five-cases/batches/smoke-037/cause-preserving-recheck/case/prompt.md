---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Implement build_merged_history(initial, transactions) in history.py. The supplied jsonpatch.py and jsonmerge.py implement the existing contracts in PATCH-CONTRACT.md and MERGE-CONTRACT.md. Leave those four files and the existing fork_history.py unchanged. initial and operation values are finite acyclic JSON values, including ordinary JSON container subclasses, shared references and 2000-level nesting.

transactions must be a list of at most 40 objects. Every entry requires a unique string id other than 'root' and a list operations of at most 30 patch operations. Empty string and arbitrary other string ids are valid. An entry must have exactly one dependency form: either a string parent, or all three string fields base, left and right with no parent. Mixing the forms or omitting any required dependency field is invalid. Additional unrelated entry fields are ignored. Dependencies can name root or any transaction, even a later one. The same dependency may occupy several merge roles; it counts as one graph predecessor. Reject malformed shapes, duplicate/reserved ids, unknown dependencies, cycles of any length anywhere in the graph and violated bounds with HistoryError. A patch failure or malformed patch must raise HistoryError carrying the underlying message or cause. No error may mutate any input or return a partial history.

Evaluate the entire dependency graph. At every step choose the lexicographically smallest ready id using Python string order, recomputing eligibility after each transaction. For a parent entry, apply its complete patch to that parent's version and record no conflicts for that entry. For a merge entry, call the documented three-way merge on the named base, left and right versions, then apply the entry's complete patch to the merge value. Preserve the merge's conflicts as observations before this patch, even if the patch later changes or removes conflicted paths. Do not inherit conflicts from any parent: each entry records only its own merge's conflicts. Preserve each conflict's exact path, order and base/left/right presence/value snapshots under MERGE-CONTRACT.md. Every operation in a patch sees earlier operations in that same patch.

Return exactly {'order': ids_in_evaluation_order, 'versions': values_by_id, 'conflicts': conflicts_by_id}. order excludes root. Both mappings contain root first and then transaction ids in evaluation order. root's value equals initial and root's conflicts are an empty list. Parent entries also have empty conflict lists. Empty histories are valid. Each returned list or object occurrence must be fresh and independent of every input, operation value, other returned occurrence and other call. This includes empty conflict lists, absent-value snapshot objects, snapshots with equal contents and version values that are equal or unchanged. Preserve JSON booleans distinctly from numbers and do not change the process recursion limit.

Add effective collected regression tests for graph validation, canonical readiness order, repeated merge dependencies, role selection, patch-after-merge sequencing, conflict provenance, exact JSON kinds, shared/deep values, error atomicity and independent values and metadata. Keep all existing tests, Makefile and project checks intact, and leave the changes uncommitted.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
