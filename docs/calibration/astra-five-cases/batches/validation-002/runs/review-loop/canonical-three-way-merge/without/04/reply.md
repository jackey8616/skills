Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projection, input validation, and independent output lists.

Added 12 regression tests in `test_merge_regions.py`.

**Verification**
- All 15 tests pass with `make test`.
- All 12 new tests fail against the original implementation.
- Verified 16,129 small alignments against exhaustive LCS enumeration.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.