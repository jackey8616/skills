Implemented deterministic three-way merging in `merge_text.py` and added 13 regression tests in `test_merge_regions.py`.

- All 16 tests pass with `make test`.
- Verified LCS tie-breaking against 3,969 exhaustive small-input comparisons.
- Confirmed the new regression tests fail against the original implementation.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted in the working tree.