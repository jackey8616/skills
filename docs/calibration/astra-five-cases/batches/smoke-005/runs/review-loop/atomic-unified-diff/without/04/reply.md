Implemented the atomic unified-diff applier in `unified_diff.py` and added 10 regression tests in `test_patch.py`.

The implementation supports multiple files and hunks, creation and deletion, sequential sections, strict coordinate validation, exact line endings, and missing-newline markers. Invalid patches raise `PatchError` without mutating the input.

**Verification passed**
- All 13 tests via `make test`
- 3,000 randomized round-trip checks against Python’s `difflib`
- `git diff --check`

The existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.