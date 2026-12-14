Implemented deterministic three-way merging in `merge_text.py` and added 13 regression tests in `test_merge_regions.py`.

- All 16 tests pass with `make test`.
- The new regression tests fail against the original implementation.
- Exhaustive checks verified 961 alignment pairs and 29,791 merge-region combinations.

Existing tests, the Makefile, and the project check list remain unchanged. All changes are uncommitted in the working tree.