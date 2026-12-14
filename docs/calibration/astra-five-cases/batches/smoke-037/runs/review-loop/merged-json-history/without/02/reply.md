Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent values and metadata.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.