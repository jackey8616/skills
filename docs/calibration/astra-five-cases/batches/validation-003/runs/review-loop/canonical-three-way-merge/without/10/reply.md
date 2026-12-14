Implemented deterministic three-way merging in `merge_text.py` with the specified LCS tie-breaking, overlap rules, conflict projections, input validation, and independent output payloads.

Added 12 regression tests in `test_merge_regions.py`.

**Verification**
- All 15 tests pass with `make test`.
- The new regression suite fails against the original implementation.
- Exhaustively verified 3,969 small-input LCS alignments.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.