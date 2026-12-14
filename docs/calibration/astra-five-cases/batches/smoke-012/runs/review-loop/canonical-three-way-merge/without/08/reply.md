Implemented the deterministic three-way merge in `merge_text.py` with the specified LCS tie-breaking, overlap regions, conflict projection, input validation, and independent output lists.

Added 12 regression tests in `test_merge_regions.py`.

- All 15 tests pass with `make test`.
- All 12 new tests fail against the original implementation.
- Verified LCS tie-breaking against 3,969 exhaustive alignment cases.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.