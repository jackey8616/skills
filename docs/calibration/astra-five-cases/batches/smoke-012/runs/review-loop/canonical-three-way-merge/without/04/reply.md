Implemented deterministic three-way merging in `merge_text.py` with exact LCS tie-breaking, connected overlap regions, conflict projection, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. All fail against the original implementation and pass with the new implementation.

**Verification**
- All 15 tests pass with `make test`.
- Verified 3,969 alignments against exhaustive reference results.
- Verified merging 160 adjacent edits.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.