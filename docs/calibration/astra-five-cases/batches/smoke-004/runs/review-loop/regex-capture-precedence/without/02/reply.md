Implemented the regex matcher in `mini_regex.py`, including full pattern validation, leftmost-longest matching, capture tie-breaking, and repeated-group resets.

Added regression coverage in `test_regex_features.py` for all requested cases.

**Verification:** All 12 tests pass with `make test`, and `git diff --check` passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.