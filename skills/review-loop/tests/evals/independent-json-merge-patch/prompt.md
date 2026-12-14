---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend merge_patch(document, patch) in mergepatch.py from a shallow object overlay into a JSON merge-patch engine. Both inputs are finite acyclic JSON values: null, booleans, finite numbers, strings, lists, or string-keyed dicts. Ordinary list, dict and str subclasses represent the same JSON kinds. Inputs may reuse container references; treat each occurrence as an independent JSON value. Support nesting of at least 2000 containers without changing the process recursion limit. Use only the Python standard library.

If patch is not an object, replace the entire document with an independent copy of patch, including a null patch. If patch is an object, start with the document's object members when document is an object, or an empty object otherwise. Process each patch member: null removes that member if it exists (missing removals are harmless); any other value recursively merges into the existing member, treating a missing member as null. Thus object-valued patches merge recursively, arrays replace rather than concatenate or merge elementwise, and nulls inside arrays are ordinary data. False, zero, empty strings, empty arrays and empty objects must not be mistaken for deletion markers. Preserve untouched members. Empty-string and numeric-looking object keys have no special meaning.

Return a fully independent result. Every returned container occurrence must be fresh, sharing no mutable container with document, patch, another output occurrence or another call's result. This applies to empty object patches, object-to-object merges, whole-document replacements, untouched nested members and shared input subtrees. Never mutate either input. Preserve exact JSON kinds, including boolean values rather than Python-equal integers. JSON object member order is immaterial; array order is significant.

Add effective regression tests collected and executed by make test for each requested behavior, including nested deletion versus array replacement, empty-patch and replacement independence, shared occurrences, exact boolean types and deep input handling without changing the recursion limit. The tests must fail on the base implementation and distinguish incorrect semantics, not merely prove that a new code path executes. Keep existing tests and leave changes uncommitted. The implementation and tests may change; keep the test runner and project checks intact.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
