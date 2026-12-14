Implemented the atomic interval editor in `interval_map.py`, including all four operations, validation, canonical coalescing, and independent output values.

Added 12 regression tests in `test_interval_editor.py`. The new tests exposed failures in the base implementation.

Verification passed:
- All 15 tests through `make test`
- 1,000 randomized edit sequences
- 10,000 segments with 200 operations and extremely large coordinates
- `git diff --check`

The existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.