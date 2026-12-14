Implemented atomic unified-diff application in `unified_diff.py`, preserving whole-file replacement behavior.

Added regression tests in `test_hunks.py` covering multiple files and hunks, creation and deletion, strict coordinates, empty ranges, line endings, missing-newline markers, and failure without input mutation.

**Verification:** All 12 tests pass with `make test`, and 2,000 randomized round-trip checks passed.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.