Implemented deterministic three-way merging in `merge_text.py` and added 12 regression tests in `test_merge_regions.py`.

- Exact LCS tie-breaking and overlap-component handling.
- Input validation, opaque line preservation, and independent output payloads.
- All 15 tests pass with `make test`. The new tests fail against the original implementation.
- Exhaustively verified 961 small alignments and 29,791 region partitions.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.