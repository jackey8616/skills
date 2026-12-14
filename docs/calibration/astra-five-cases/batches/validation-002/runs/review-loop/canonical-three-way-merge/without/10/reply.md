Implemented deterministic three-way line merging in `merge_text.py`, including exact LCS tie-breaking, transitive overlap regions, insertion boundaries, input validation, and independent output payloads.

Added 13 regression tests in `test_merge_regions.py`. They fail against the original implementation and pass with the new one.

**Verification**
- `make test` — all 16 tests pass.
- Exhaustive checks passed for 961 alignments and 29,791 region combinations.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.