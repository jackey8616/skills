Implemented `build_history` in `history.py` and added 10 regression tests covering graph validation, canonical ordering, fork isolation, sequential patches, JSON types, deep and shared values, error handling, and output independence.

**Verification:** All 12 tests pass with `make test`. `git diff --check` also passes.

The patch engine, contract, existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.