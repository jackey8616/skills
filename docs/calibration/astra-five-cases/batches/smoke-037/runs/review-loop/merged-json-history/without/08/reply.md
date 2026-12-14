Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

The implementation covers graph validation, canonical evaluation order, repeated dependencies, merge-before-patch sequencing, conflict preservation, and independent JSON values.

**Verification:** All 11 tests pass with `make test`, including 2,000-level nesting. `git diff --check` also passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.