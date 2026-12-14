Implemented `build_history` in `history.py` and added eight regression tests in `test_history_regressions.py`.

The implementation validates the complete dependency graph, evaluates transactions in canonical readiness order, preserves fork isolation, and handles shared and deeply nested JSON values without changing the recursion limit.

**Verification:** All 10 tests pass with `make test`. `git diff --check` passes.

The patch engine, contract, existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.