Implemented `build_history` in `history.py` with graph validation, canonical evaluation order, isolated versions, and patch error handling.

Added nine regression tests covering the requested behavior, including shared references, 2,000-level nesting, and empty-history independence.

**Verification:** All 11 tests pass with `make test`. `git diff --check` passes.

The patch engine, contract, existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.