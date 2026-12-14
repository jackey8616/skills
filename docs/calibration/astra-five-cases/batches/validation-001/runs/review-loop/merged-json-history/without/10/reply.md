Implemented `build_merged_history` in `history.py` and added nine regression tests in `test_merged_history.py`.

Coverage includes graph validation, canonical evaluation order, repeated dependencies, merge sequencing, conflict provenance, JSON type preservation, 2,000-level nesting, error atomicity, and independent output containers.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

All protected files and existing tests remain unchanged. Changes are uncommitted.