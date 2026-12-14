Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, transitive overlap handling, conflict projection, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. They fail against the original implementation.

**Verification**
- All 15 tests pass with `make test`.
- Exhaustive checks passed for 3,969 alignments and 29,791 region groupings.
- `git diff --check` passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.