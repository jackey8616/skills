Implemented deterministic three-way merging in `merge_text.py`, including exact LCS tie-breaking, overlap components, conflict projections, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. All failed against the original implementation.

**Verification**
- `make test` passes all 15 tests.
- Exhaustive LCS checks pass for 3,969 input pairs.
- `git diff --check` passes.

The existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.