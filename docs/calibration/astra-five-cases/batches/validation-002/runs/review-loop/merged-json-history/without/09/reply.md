Implemented `build_merged_history` in `history.py` and added 10 regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and handles deep and shared JSON values independently.

**Verification:** All 12 tests pass with `make test`. `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.