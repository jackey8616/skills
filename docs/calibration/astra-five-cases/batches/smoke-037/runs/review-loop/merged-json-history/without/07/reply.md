Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py` covering all requested behaviors, including 2,000-level nesting and independent conflict snapshots.

**Verification:** All 10 tests pass with `make test`, and `git diff --check` passes.

The supplied engines, contracts, `fork_history.py`, existing tests, and Makefile remain unchanged. All changes are uncommitted.