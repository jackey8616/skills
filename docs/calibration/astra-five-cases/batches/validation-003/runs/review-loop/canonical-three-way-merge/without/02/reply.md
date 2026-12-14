Implemented the deterministic three-way merge in `merge_text.py` and added 11 regression tests in `test_merge_regions.py`.

- Exact lexicographic LCS tie-breaking and overlap handling.
- Input validation, conflict projection, and independent output lists.
- Full 160-line input support using only the standard library.

**Verification:** All 14 tests pass with `make test`. The new regression suite failed against the original implementation. Independent exhaustive checks also verified 3,969 alignments and 250,047 region partitions.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.