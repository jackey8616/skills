Implemented `build_history` in `history.py` with graph validation, canonical evaluation ordering, isolated versions, and patch error handling.

Added nine regression tests covering the requested edge cases, including shared references and 2,000-level nesting.

**Verification:** All 11 tests pass with `make test`. `git diff --check` passes. The patch engine, contract, existing tests, Makefile, and project checks remain unchanged.

Changes are uncommitted.