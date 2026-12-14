Implemented `build_history` in `history.py` with graph validation, canonical evaluation ordering, parent-based patching, independent snapshots, and `HistoryError` handling.

Added seven regression tests covering the requested edge cases, including shared references and 2,000-level nesting.

**Verification:** All 9 tests pass with `make test`, and `git diff --check` passes.

The patch engine, contract, existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.