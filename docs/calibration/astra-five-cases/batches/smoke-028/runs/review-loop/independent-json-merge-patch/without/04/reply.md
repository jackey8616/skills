Implemented the JSON merge-patch engine in `mergepatch.py` using iterative traversal. It handles nested merges, deletions, replacements, shared references, and independent copies without changing the recursion limit.

Added nine regression tests covering the requested behaviors, including nesting beyond 2,000 containers. All nine failed against the original implementation.

**Verification:** All 12 tests pass with `make test`, and `git diff --check` passes.

The existing tests and project checks remain intact. Changes are uncommitted.