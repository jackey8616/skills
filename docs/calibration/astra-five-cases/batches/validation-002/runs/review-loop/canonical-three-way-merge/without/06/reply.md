Implemented deterministic three-way merging in `merge_text.py`, including exact LCS tie-breaking, transitive overlap regions, insertion boundaries, conflict projections, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. All fail against the original implementation.

**Verification**
- All 15 tests pass with `make test`.
- Exhaustive checks passed for 961 alignments and 29,791 region partitions.
- `git diff --check` passed.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.