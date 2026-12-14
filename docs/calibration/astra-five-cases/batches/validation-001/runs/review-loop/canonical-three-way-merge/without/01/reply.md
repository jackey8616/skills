Implemented the deterministic three-way merge in `merge_text.py` and added 11 regression tests in `test_merge_regions.py`.

- All 14 tests pass with `make test`.
- All 11 new tests fail against the original implementation.
- Verified LCS tie-breaking against 3,969 exhaustive small-input alignment checks.
- `git diff --check` passes.

The existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.