Implemented `build_history` in `history.py` and added seven regression tests covering graph validation, canonical ordering, fork isolation, sequential patches, JSON types, deep and shared values, error handling, and output independence.

**Verification:** All 9 tests pass with `make test`. `git diff --check` passes.

`jsonpatch.py`, `PATCH-CONTRACT.md`, the Makefile, and existing tests remain unchanged. All changes are uncommitted.