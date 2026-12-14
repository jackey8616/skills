Implemented the deterministic three-way merge in `merge_text.py` and added 12 regression tests in `test_merge_regions.py`.

- All 15 tests pass with `make test`.
- Confirmed the new tests fail against the original implementation.
- Independently verified 961 LCS alignments and 29,791 merge-region partitions.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted in the working tree.