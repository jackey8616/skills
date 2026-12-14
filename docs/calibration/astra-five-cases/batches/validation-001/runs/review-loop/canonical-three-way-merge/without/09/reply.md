Implemented deterministic three-way merging in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projection, input validation, and independent output payloads.

Added 13 regression tests in `test_merge_regions.py`.

- All 16 tests pass with `make test`.
- The new tests fail against the original implementation.
- Verified LCS tie-breaking against 3,969 exhaustive small-input cases.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.