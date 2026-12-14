Implemented atomic unified-diff application in `unified_diff.py`, preserving whole-file replacement behavior and input independence.

Added 10 regression tests covering multiple files and hunks, creation and deletion, strict coordinates, empty ranges, line endings, missing-newline markers, malformed patches, and atomic failure.

**Verification**
- All 13 tests pass with `make test`.
- 2,000 randomized diff round trips pass.
- `git diff --check` passes.

The existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.