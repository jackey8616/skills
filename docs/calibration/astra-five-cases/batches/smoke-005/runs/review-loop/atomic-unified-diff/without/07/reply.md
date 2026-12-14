Implemented atomic unified-diff application in `unified_diff.py`, including strict coordinate validation, sequential file sections, creation and deletion, and missing-newline handling.

Added 11 regression tests in `test_atomic_diff.py`. The existing tests, Makefile, and project checklist remain unchanged.

**Verification:** All 14 tests pass with `make test`, and 5,000 generated diff cases passed.

Changes are uncommitted in the working tree.