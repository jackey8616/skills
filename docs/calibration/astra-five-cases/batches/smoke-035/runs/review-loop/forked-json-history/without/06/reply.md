Implemented `build_history` in `history.py` with complete graph validation, canonical evaluation ordering, parent-specific patches, and independent JSON values.

Added eight regression tests in `test_versions.py`, covering malformed inputs, cycles, bounds, fork isolation, sequential patches, JSON types, shared references, and 2,000-level nesting.

**Verification:** All 10 tests pass with `make test`. `git diff --check` passes. The patch engine, contract, existing tests, Makefile, and project checks remain unchanged.

All changes are uncommitted.