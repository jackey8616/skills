Implemented the atomic interval editor in `interval_map.py` with all four operations, input validation, canonical coalescing, and independent output values.

Added 12 regression tests in `test_editor.py` and confirmed they fail against the base implementation.

**Verification passed**
- All 15 tests via `make test`
- 500 randomized operation sequences
- Scale check with 10,000 segments, 200 operations, and extremely large coordinates

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.