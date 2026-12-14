Implemented deterministic three-way merging in `merge_text.py` and added 12 regression tests in `test_merge_regions.py`.

- All 15 tests pass with `make test`.
- The new tests fail against the original implementation.
- Independently verified 961 LCS alignments and 29,791 merge-region graphs against exhaustive reference calculations.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.