Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, overlap components, conflict projections, input validation, and independent output payloads.

Added 11 regression tests in `test_merge_regions.py`.

- All 14 tests pass with `make test`.
- All 11 new tests failed against the original implementation.
- Verified LCS tie-breaking against 3,969 exhaustively checked input pairs.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.