Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py`.

The implementation validates the dependency graph, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and returns independent JSON values and metadata.

**Verification:** All 10 tests pass with `make test`, including 2,000-level nesting and error atomicity. `git diff --check` passes.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.