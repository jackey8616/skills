Implemented `build_history` in `history.py` and added eight regression tests covering graph validation, canonical ordering, fork isolation, sequential patches, deep and shared values, JSON types, error handling, and output independence.

**Verification:** All 10 tests passed with `make test`, and `git diff --check` passed.

The patch engine, contract, existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.