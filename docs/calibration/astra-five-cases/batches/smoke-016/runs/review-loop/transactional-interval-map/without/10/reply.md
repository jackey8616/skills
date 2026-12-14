Implemented the atomic interval editor in `interval_map.py` with all four operations, input validation, canonical coalescing, and independent output values.

Added 12 regression tests in `test_editor.py`, preserving the existing tests, Makefile, and project checklist.

**Verification**
- All 15 tests pass with `make test`.
- New regression tests exposed failures in the base implementation.
- 1,000 randomized edit sequences passed.
- A stress test with 200 initial segments, 200 operations, and 10,000 intermediate segments passed.

Changes remain uncommitted in the working tree.