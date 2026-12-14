Implemented `build_merged_history` in `history.py` and added nine collected regression tests in `test_merged_history.py`.

The implementation covers graph validation, canonical evaluation order, repeated dependencies, merge-before-patch sequencing, conflict preservation, error atomicity, and independent deep values.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.