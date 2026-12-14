Implemented the atomic interval editor in `interval_map.py` with all four operations, input validation, canonical coalescing, and independent output containers.

Added 12 regression tests in `test_edits.py`.

- All 15 tests pass with `make test`.
- All 12 new tests fail individually on the original implementation.
- Randomized verification and a 10,000-segment stress test passed.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.