Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py`.

The implementation validates the dependency graph, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent JSON values and metadata.

**Verification:** All 10 tests pass with `make test`. `git diff --check` also passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.