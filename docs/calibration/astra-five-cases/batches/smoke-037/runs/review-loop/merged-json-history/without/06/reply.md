Implemented `build_merged_history` in `history.py` and added 10 regression tests in `test_merged_history.py`.

Coverage includes graph validation, canonical ordering, merge roles, patch sequencing, conflict provenance, JSON types, deep and shared values, atomic failures, and container independence.

**Verification:** All 12 tests pass with `make test`. `git diff --check` also passes.

All protected files, existing tests, and project checks remain unchanged. Changes are uncommitted.