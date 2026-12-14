Implemented deterministic three-way merging in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projections, input validation, and independent output payloads.

Added 13 regression tests in `test_merge_regions.py`. All failed against the original implementation.

**Verification**
- `make test` passes all 16 tests.
- All 3,969 exhaustive short-input alignment checks passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.