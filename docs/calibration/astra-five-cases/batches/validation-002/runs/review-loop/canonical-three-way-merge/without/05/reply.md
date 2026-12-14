Implemented deterministic three-way merging in `merge_text.py` and added 12 regression tests in `test_merge_regions.py`.

- Exact LCS tie-breaking and connected-component merge regions.
- Input validation, opaque line preservation, and independent output payloads.
- Conflict handling and coalescing of accepted text.

**Verification:** All 15 tests pass with `make test`. The new tests failed against the original implementation. Independent exhaustive checks also verified 961 alignments and 29,791 component partitions.

Existing tests, Makefile, and project check list remain intact. All changes are uncommitted.