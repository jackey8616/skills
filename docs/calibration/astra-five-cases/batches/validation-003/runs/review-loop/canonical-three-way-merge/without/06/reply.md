Implemented deterministic three-way merging in `merge_text.py` with the specified LCS tie-breaking, overlap rules, conflict projections, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`. The original implementation fails the new coverage.

**Verification passed**
- All 15 tests via `make test`
- 3,969 exhaustive alignment comparisons
- 29,791 region graph comparisons
- `git diff --check`

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.