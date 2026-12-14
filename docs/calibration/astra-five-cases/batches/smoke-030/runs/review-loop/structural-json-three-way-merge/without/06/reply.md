Implemented `merge_documents` in `jsonmerge.py` and added 10 regression tests in `test_merge_rules.py`.

The implementation supports deterministic conflict ordering, exact JSON equality, atomic arrays, independent snapshots, and deep nesting without changing the recursion limit.

**Verification**
- All 13 tests pass with `make test`.
- Regression tests fail against the original implementation.
- Stress checks passed with 50,000 containers and 16,000 levels of nesting.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain intact. Changes are uncommitted.