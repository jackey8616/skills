Implemented `build_merged_history` in `history.py` with graph validation, canonical evaluation order, three-way merges, sequential patches, and independent conflict snapshots.

Added nine regression tests in `test_merged_history.py`, covering all requested areas, including 2,000-level nesting and error atomicity.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.