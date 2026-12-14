Implemented atomic unified-diff application in `unified_diff.py`, preserving whole-file replacement and leaving the input mapping unchanged on success or failure.

Added 10 regression tests covering multiple files and hunks, creation and deletion, strict coordinates, empty ranges, line endings, missing-newline markers, malformed patches, and atomic failures.

**Verification**
- All 13 tests pass with `make test`.
- 2,000 generated diff round trips pass.
- `git diff --check` passes.

Existing tests, the Makefile, and the project check list remain unchanged. All changes are uncommitted.