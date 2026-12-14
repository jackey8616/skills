Implemented `merge_documents` in `jsonmerge.py` and added 10 regression tests in `test_merge.py`.

The implementation supports deterministic conflict ordering, exact JSON equality, missing versus null, atomic arrays, independent snapshots, and deep nesting without changing the recursion limit.

**Verification**
- All 13 tests pass with `make test`.
- Confirmed the regression suite fails on the original implementation.
- Verified nesting of 2,200 containers and expansion of 50,000 containers.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain untouched. Changes are uncommitted.