Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical readiness order, preserves pre-patch merge conflicts, and supports independent JSON values with 2,000-level nesting.

**Verification:** All 10 tests pass with `make test`, and `git diff --check` passes.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.