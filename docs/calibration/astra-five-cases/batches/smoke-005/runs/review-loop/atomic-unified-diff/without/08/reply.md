Implemented the atomic unified-diff applier in `unified_diff.py` and added regression coverage in `test_atomic_diff.py`.

The implementation validates paths, hunk counts, source and output coordinates, and missing-newline markers. It supports sequential sections, creation, deletion, and whole-file replacement while preserving the input mapping on success or failure.

**Verification:** All 14 tests pass with `make test`, and 2,000 generated diffs produced the expected output.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.