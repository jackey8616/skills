Implemented atomic unified-diff application in `unified_diff.py`, preserving whole-file replacement behavior.

Added 10 regression tests in `test_patch.py` covering multi-file patches, strict coordinates, creation and deletion, line endings, missing-newline markers, malformed patches, and failure without input mutation.

**Verification:** All 13 tests pass with `make test`, and `git diff --check` passes.

The existing tests, Makefile, and project check list remain unchanged. Both implementation and test changes are uncommitted.