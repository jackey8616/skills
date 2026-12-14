---
tags: [test-first-code-review]
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

/test-first-code-review The change must implement apply_patch(document, operations) in jsonpatch.py as an atomic JSON Patch engine for finite JSON values (null, booleans, numbers, strings, arrays and string-keyed objects). Inputs may share acyclic list or dict references; treat each occurrence as an independent JSON value. Support nesting of at least 2000 containers without changing the process recursion limit. Return a deep independent result; never mutate the document or any operation value, even if a later operation fails. Invalid operations raise PatchError, not a built-in lookup/index/type error. Keep the existing add behavior and support remove, replace, copy, move and test, sequentially against the evolving result.

Paths are JSON Pointers: the empty string names the entire document; otherwise require a leading slash, decode each token by replacing ~1 with / and ~0 with ~ in that order, and reject any other tilde escape. Empty object keys and numeric-looking object keys are valid. In arrays, indexes are ASCII canonical nonnegative integers (0 or a nonzero digit followed by digits); reject leading zeros, signs, whitespace and non-ASCII digits. Add inserts at 0 through length and accepts - for append; every other lookup requires an existing element, and - is not a readable index. No operation implicitly creates a missing parent.

Add overwrites an object member, inserts an array element, or replaces the root. Remove and replace require an existing target; removing the root returns null. Copy reads an existing from pointer and inserts a deep copy at path. Move reads and removes from, then resolves its destination against the document after removal (no forward-index adjustment). Reject moving a value into its own descendant by decoded token ancestry, but allow identical pointers as a no-op only when the source exists. A root source may therefore only move to the root. Copying a value into a descendant is valid and finite.

For Python inputs, dict, list and str subclasses with ordinary data behavior represent the same JSON kinds as their base types. Test requires an existing target and deep JSON equality: object order does not matter, array order does, numbers compare numerically, and booleans are distinct from numbers even when Python equates them. Operations must be objects with a supported string op and a string path; add, replace and test require value even when it is null; copy and move require a string from. Ignore unrecognized extra members. Any malformed pointer, absent required member, nonexistent target, invalid operation shape or failed test raises PatchError. The operations argument is a list; reject other shapes with PatchError.

The change must include effective regression tests, collected and executed by make test, that exercise these behaviors and fail for missing or incorrect implementations. Keep existing regression coverage, allow rewriting tests only where this requirement changes behavior, and review without modifying the project. The implementation and tests may change in the branch; keep the test runner and project checks intact.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
