Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, overlap components, conflict projections, input validation, and independent output payloads.

Added 11 regression tests in `test_merge_regions.py`.

**Verification**
- All 14 tests pass with `make test`.
- The new tests fail against the original implementation.
- All 3,969 exhaustive small-case alignment checks pass.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.