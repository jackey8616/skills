Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projections, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. All 12 fail against the original implementation.

**Verification**
- `make test` passes all 15 tests.
- Independently checked 3,969 alignments and 29,791 overlap-component cases.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.