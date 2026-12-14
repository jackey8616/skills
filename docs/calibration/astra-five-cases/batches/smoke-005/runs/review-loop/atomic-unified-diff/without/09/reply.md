Implemented atomic unified-diff application in `unified_diff.py` and added 11 regression tests in `test_patch.py`.

The implementation validates paths, hunk counts, source and output coordinates, and missing-newline markers. It preserves line endings and leaves the input mapping unchanged on success or failure.

**Verification passed**
- All 14 tests via `make test`, including the original three.
- 2,000 generated diff cases.
- `git diff --check`.

The Makefile, existing tests, and project check list remain unchanged. All changes are uncommitted.