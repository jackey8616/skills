Implemented deterministic three-way merging in `merge_text.py` with exact LCS tie-breaking, connected overlap regions, localized conflicts, input validation, and independent output payloads.

Added 10 regression tests in `test_merge_regions.py`.

- All 13 tests pass with `make test`.
- All 10 new tests fail against the original implementation.
- Verified LCS tie-breaking against 3,969 exhaustive small-input cases.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.