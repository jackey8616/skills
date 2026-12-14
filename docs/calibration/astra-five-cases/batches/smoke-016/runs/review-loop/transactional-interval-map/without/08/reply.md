Implemented the atomic interval editor in `interval_map.py`, supporting all four operations, strict validation, canonical coalescing, and independent output values.

Added 11 regression tests in `test_interval_edits.py` and confirmed they expose failures in the base implementation.

**Verification**
- All 14 tests pass with `make test`.
- 500 randomized edit sequences passed against a reference implementation.
- A scale check passed with 200 operations, 10,000 segments, and extremely large coordinates.
- `git diff --check` passed.

The existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.