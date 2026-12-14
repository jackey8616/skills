Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict JSON Pointer validation, deep-copy isolation, and JSON-aware equality.

Added 15 regression tests in `test_patch.py`, preserving existing coverage and project checks.

**Verification:** All 18 tests pass with `make test`. The original implementation fails 12 of the new tests. `git diff --check` also passes.

Changes remain uncommitted.