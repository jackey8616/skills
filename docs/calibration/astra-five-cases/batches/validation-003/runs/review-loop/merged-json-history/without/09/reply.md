Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent values and metadata across deep and shared JSON inputs.

**Verification:** All 11 tests passed with `make test`. `git diff --check` passed.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.