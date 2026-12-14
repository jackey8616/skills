Implemented the atomic interval editor in `interval_map.py` with all four operations, strict validation, canonical coalescing, and independent output values.

Added 12 regression tests in `test_editor.py`. The new suite failed against the base implementation.

**Verification passed**
- All 15 tests through `make test`
- 1,000 randomized edit sequences
- Scale check with 200 initial segments, 200 operations, and 10,000 resulting segments
- `git diff --check`

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.