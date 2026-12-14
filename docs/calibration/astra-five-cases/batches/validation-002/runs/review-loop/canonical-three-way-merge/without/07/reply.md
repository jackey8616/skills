Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, boundary insertions, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py` and confirmed they fail against the original implementation.

**Verification**
- All 15 tests pass with `make test`.
- 961 exhaustive alignment comparisons and 29,791 region comparisons passed.
- `git diff --check` passed.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.