Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projection, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. All failed against the original implementation.

**Verification**
- `make test` passes all 15 tests.
- Exhaustive checks verified 3,969 alignments and 29,791 region sets.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.