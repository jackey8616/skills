Implemented `build_merged_history` in `history.py` and added 10 regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent values and snapshots.

**Verification:** All 12 tests pass with `make test`. `git diff --check` also passes.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.