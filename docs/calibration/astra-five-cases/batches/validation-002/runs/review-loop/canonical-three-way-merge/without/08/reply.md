Implemented deterministic three-way merging in `merge_text.py`, including exact LCS tie-breaking, transitive overlap regions, conflict projections, input validation, and independent output payloads.

Added 13 regression tests in `test_merge_regions.py`.

- All 16 tests pass with `make test`.
- New tests confirmed to fail against the original implementation.
- Exhaustively verified 961 small alignments and 29,791 region partitions.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.