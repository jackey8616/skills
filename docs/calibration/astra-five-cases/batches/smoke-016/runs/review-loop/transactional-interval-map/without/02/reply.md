Implemented the atomic interval editor in `interval_map.py` and added 11 regression tests in `test_editor.py`.

All four operations support clipping, gaps, arbitrary integer coordinates, canonical coalescing, and independent JSON values.

**Verification**
- All 14 tests pass with `make test`.
- The new tests fail against the original implementation.
- 1,000 randomized edit sequences passed.
- The stress test passed with 200 initial segments, 200 operations, and 10,000 intermediate segments.

Existing tests, the Makefile, and the project check list remain unchanged. All changes are uncommitted.