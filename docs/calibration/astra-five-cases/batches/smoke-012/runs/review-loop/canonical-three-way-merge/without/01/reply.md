Implemented deterministic three-way line merging in `merge_text.py` and added 12 regression tests in `test_merge_regions.py`.

- All 15 tests pass with `make test`.
- Confirmed the new tests fail against the original implementation.
- Exhaustively verified 961 alignments and 29,791 merge-region combinations against independent reference logic.

The existing tests, Makefile, and project checklist remain unchanged. Both implementation and test changes are uncommitted.