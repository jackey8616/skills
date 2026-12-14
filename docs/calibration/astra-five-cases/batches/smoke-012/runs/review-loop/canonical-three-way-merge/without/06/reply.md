Implemented deterministic three-way line merging in `merge_text.py` and added 11 regression tests in `test_merge_regions.py`.

- All 14 tests pass with `make test`.
- All 11 new tests fail against the original implementation.
- Verified LCS tie-breaking against 3,969 exhaustively checked input pairs.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.