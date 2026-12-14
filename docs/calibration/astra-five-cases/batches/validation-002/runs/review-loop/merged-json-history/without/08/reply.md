Implemented `build_merged_history` in `history.py` and added eight regression tests in `test_merged_history.py`.

The implementation covers graph validation, canonical evaluation order, three-way merges, sequential patches, conflict preservation, and independent values and metadata.

**Verification:** All 10 tests pass with `make test`, including 2,000-level nesting. `git diff --check` also passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.