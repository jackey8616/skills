Implemented the deterministic three-way merge in `merge_text.py` and added 11 regression tests in `test_merge_regions.py`.

- Exact LCS tie-breaking and overlap-component merging
- Input validation, opaque line preservation, and independent output payloads
- Correct conflict boundaries, empty results, and accepted-chunk coalescing

**Verification:** All 14 tests pass with `make test`. The new tests failed against the original implementation. Additional exhaustive checks verified 961 alignments and 29,791 overlap-component partitions.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.