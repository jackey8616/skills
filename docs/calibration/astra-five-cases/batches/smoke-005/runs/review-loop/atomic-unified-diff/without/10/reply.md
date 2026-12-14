Implemented the atomic unified-diff applier in `unified_diff.py` and added regression coverage in `test_patch.py`.

The implementation validates paths, hunk counts, source and output coordinates, line endings, and missing-newline markers. It supports sequential file operations without mutating the input, including on failure.

**Verification**
- All 14 tests pass with `make test`.
- 3,000 generated diff round trips pass.
- `git diff --check` passes.

The original tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.