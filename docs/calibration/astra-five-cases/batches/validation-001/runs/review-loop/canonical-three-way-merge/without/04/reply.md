Implemented deterministic three-way line merging in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projection, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`.

**Verification**
- All 15 tests pass with `make test`.
- All 12 new tests fail on the original implementation.
- Exhaustively verified 3,969 short-input alignments against a brute-force reference.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.