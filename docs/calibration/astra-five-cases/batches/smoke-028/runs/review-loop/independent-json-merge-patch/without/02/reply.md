Implemented the JSON merge-patch engine in `mergepatch.py` with recursive merge semantics, null deletion, array replacement, and fully independent output containers.

The implementation uses an explicit stack and handles nesting of 2,100 containers without changing the recursion limit.

Added 10 regression tests, all confirmed to fail against the original implementation.

**Verification**
- `make test` — all 13 tests passed.
- `git diff --check` — passed.

Existing tests, the test runner, and project checks remain intact. Changes are uncommitted.