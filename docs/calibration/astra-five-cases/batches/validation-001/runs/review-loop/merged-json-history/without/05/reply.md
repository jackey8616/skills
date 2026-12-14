Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

The implementation covers graph validation, canonical evaluation order, merge and patch sequencing, conflict preservation, atomic errors, and independent deep values.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

Only `history.py` and the new test file changed. All protected files remain unchanged, and the changes are uncommitted.