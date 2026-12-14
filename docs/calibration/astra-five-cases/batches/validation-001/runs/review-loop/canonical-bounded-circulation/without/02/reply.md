Implemented `minimum_flow` in `flow.py` with bounded integer flows, negative costs and circulations, exact lexicographic tie-breaking, and full input validation.

Added 12 regression tests in `test_bounded_flow.py`.

Verification passed:
- All 15 tests via `make test`.
- 3,000 randomized comparisons against exhaustive search.
- Confirmed the new tests fail against the original implementation.
- `git diff --check`.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.