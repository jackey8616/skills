Implemented deterministic three-way merging in `merge_text.py` and added 11 regression tests in `test_merge_regions.py`.

- All 14 tests pass with `make test`.
- The new tests produced 23 failures against the original implementation.
- Independently verified 3,969 LCS alignments and 29,791 merge-region partitions against exhaustive reference calculations.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted in the working tree.