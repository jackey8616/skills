Implemented `build_merged_history` in `history.py` and added 10 regression tests in `test_merged_history.py`.

The implementation validates the complete dependency graph, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent JSON values and metadata.

**Verification:** All 12 tests passed with `make test`, including 2000-level nesting. `git diff --check` passed.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.