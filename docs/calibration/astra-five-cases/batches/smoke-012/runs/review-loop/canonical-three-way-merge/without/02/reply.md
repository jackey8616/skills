Implemented deterministic three-way line merging in `merge_text.py`, including exact LCS tie-breaking, transitive overlap regions, conflict projection, input validation, and independent output payloads.

Added 10 regression tests in `test_merge_regions.py`. They fail on the original implementation and pass on the updated code.

**Verification**
- All 13 tests pass with `make test`.
- 961 exhaustive alignment checks and 29,791 overlap-component checks pass.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.