Implemented the atomic interval editor in `interval_map.py` with all four operations, validation, canonical coalescing, and independent JSON output values.

Added 12 regression tests in `test_editor.py`. The new tests fail against the base implementation.

**Verification passed**
- All 15 tests through `make test`
- 1,000 randomized operation sequences against a reference model
- Stress test with 200 initial segments, 200 operations, and 10,000 resulting segments
- `git diff --check`

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.