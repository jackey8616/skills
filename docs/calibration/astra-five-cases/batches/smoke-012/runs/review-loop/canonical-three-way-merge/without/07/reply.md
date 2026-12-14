Implemented deterministic three-way line merging in `merge_text.py`, including exact LCS tie-breaking, overlap regions, conflict projection, input validation, and independent output payloads.

Added 13 regression tests in `test_regions.py`.

- All 16 tests pass with `make test`.
- The new tests fail against the original implementation.
- All 29,791 small-input cases matched an independent reference implementation.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.