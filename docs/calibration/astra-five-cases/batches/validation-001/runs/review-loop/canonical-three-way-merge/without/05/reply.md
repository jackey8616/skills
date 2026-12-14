Implemented deterministic three-way merging in `merge_text.py`, including exact LCS tie-breaking, overlap regions, conflict projection, input validation, and independent output payloads.

Added 11 regression tests in `test_merge_regions.py`. All 14 tests pass with `make test`. The new tests also exposed failures in the base implementation.

Exhaustive small-input checks passed for 961 alignments and 29,791 overlap graphs.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.