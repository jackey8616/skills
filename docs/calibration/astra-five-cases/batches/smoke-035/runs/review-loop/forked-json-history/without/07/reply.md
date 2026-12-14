Implemented `build_history` in `history.py` with complete graph validation, canonical evaluation ordering, parent-specific patches, independent JSON values, and `HistoryError` translation.

Added eight regression tests covering the requested edge cases, including 2,000-level nesting and empty-history independence.

**Verification:** All 10 tests pass with `make test`. `git diff --check` passes.

The patch engine, contract, existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.