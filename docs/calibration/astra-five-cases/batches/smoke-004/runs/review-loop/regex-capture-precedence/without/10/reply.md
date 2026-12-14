Implemented the regex matcher in `mini_regex.py`, including full-pattern validation, capture tie-breaking, and nested capture resets. Literal search behavior is preserved.

Added regression coverage in `test_regex_features.py`.

**Verification:** All 14 tests pass with `make test`, and `git diff --check` passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.