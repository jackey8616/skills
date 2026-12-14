Implemented `build_merged_history` in `history.py` and added seven regression tests in `test_merged_history.py`.

The implementation validates the dependency graph, evaluates transactions in canonical order, preserves pre-patch merge conflicts, and returns independent values and metadata.

**Verification:** All nine tests pass with `make test`, including 2,000-level nesting. `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.