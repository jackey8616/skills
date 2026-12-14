Implemented the deterministic three-way merge in `merge_text.py`, including exact LCS tie-breaking, connected overlap regions, conflict projection, input validation, and independent output payloads.

Added 13 regression tests in `test_merge_regions.py`.

**Verification**
- All 16 tests pass with `make test`.
- All 13 new tests fail against the original implementation.
- Exhaustively verified LCS tie-breaking on 3,969 small input pairs.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.