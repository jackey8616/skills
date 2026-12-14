Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

The implementation validates the dependency graph, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent JSON values and metadata.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.