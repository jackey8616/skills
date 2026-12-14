Implemented the atomic interval editor in `interval_map.py` with all four operations, validation, canonical coalescing, and independent output values.

Added 11 regression tests in `test_interval_edits.py` and confirmed they fail against the base implementation.

Verification passed:
- All 14 tests through `make test`
- 1,000 randomized operation sequences
- A scale test with 200 initial segments, 200 operations, and 10,000 resulting segments

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.