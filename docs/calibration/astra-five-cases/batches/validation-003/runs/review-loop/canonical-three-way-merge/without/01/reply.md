Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, overlap handling, conflict projections, input validation, and independent output payloads.

Added 11 regression tests in `test_merge_regions.py`.

**Verification**
- All 14 tests pass with `make test`.
- New tests fail against the original implementation.
- Exhaustive checks pass for 961 alignments and 29,791 region comparisons.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.