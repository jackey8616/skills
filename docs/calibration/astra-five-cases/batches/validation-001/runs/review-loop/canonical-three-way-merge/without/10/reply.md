Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, boundary insertions, conflict projections, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. The new suite fails against the original implementation and passes with the updated code.

**Verification**
- All 15 tests pass with `make test`.
- Exhaustive checks passed for 961 alignments and 29,791 overlap-component comparisons.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.