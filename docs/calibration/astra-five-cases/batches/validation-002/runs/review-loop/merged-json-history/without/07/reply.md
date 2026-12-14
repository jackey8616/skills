Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and maintains independent JSON values and metadata.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

The supplied engines, contracts, existing tests, `fork_history.py`, and Makefile remain unchanged. All changes are uncommitted.