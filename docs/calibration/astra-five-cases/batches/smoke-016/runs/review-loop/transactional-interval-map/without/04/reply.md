Implemented the atomic interval editor in `interval_map.py` with all four operations, strict validation, canonical coalescing, and independent JSON value copies.

Added 11 regression tests in `test_editor.py`. The new suite failed against the base implementation.

**Verification**
- All 14 tests pass with `make test`.
- 500 randomized edit sequences passed.
- A scale check with 200 operations and 10,000 segments passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.