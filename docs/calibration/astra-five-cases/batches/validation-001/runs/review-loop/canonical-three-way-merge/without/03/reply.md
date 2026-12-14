Implemented deterministic three-way line merging in `merge_text.py` and added 13 regression tests in `test_merge_regions.py`.

- Exact LCS tie-breaking, overlap grouping, and conflict projection.
- Input validation, opaque line preservation, and independent output payloads.
- All 16 tests pass with `make test`.
- Exhaustive checks passed for 961 alignments and 29,791 overlap graphs.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.