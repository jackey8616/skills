Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py`.

The implementation validates dependencies, evaluates transactions in canonical order, preserves pre-patch conflict snapshots, and handles shared references and 2,000-level nesting without changing the recursion limit.

**Verification:** All 10 tests pass with `make test`. `git diff --check` also passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.