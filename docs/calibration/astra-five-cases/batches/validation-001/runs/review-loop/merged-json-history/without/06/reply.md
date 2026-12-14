Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent values and metadata.

**Verification:** All 10 tests passed with `make test`, including 2,000-level nesting. `git diff --check` also passed.

All protected files and existing tests remain unchanged. Changes are uncommitted.