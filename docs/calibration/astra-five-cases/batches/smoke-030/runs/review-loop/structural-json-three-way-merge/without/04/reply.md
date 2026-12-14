Implemented `merge_documents` in `jsonmerge.py` and added 10 regression tests in `test_merge_rules.py`.

The implementation handles deterministic conflict ordering, JSON equality, missing versus null, atomic arrays, independent snapshots, and deep nesting without changing the recursion limit.

Verification passed:
- All 13 tests pass with `make test`.
- All 10 new tests fail against the original implementation.
- A separate 50,000-level nesting stress test passes.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.