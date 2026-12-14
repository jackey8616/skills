Implemented `build_history` in `history.py` with graph validation, canonical evaluation ordering, fork isolation, independent JSON values, and `HistoryError` translation.

Added eight regression tests in `test_history_regressions.py`, covering the requested edge cases, including 2,000-level nesting.

**Verification:** All 10 tests pass with `make test`, and `git diff --check` passes.

Confirmed `jsonpatch.py` and `PATCH-CONTRACT.md` remain byte-for-byte unchanged. Existing tests, Makefile, and project checks are intact. Changes are uncommitted.