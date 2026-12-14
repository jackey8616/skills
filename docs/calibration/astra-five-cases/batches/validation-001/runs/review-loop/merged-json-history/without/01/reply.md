Implemented `build_merged_history` in `history.py` with graph validation, canonical evaluation order, merge-before-patch sequencing, conflict preservation, and independent output values.

Added eight regression tests in `test_merged_history.py`, covering the requested behaviors, including 2,000-level nesting and error atomicity.

**Verification:** All 10 tests pass with `make test`, and `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.