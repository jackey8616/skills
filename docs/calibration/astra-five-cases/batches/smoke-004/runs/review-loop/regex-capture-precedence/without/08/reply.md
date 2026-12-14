Implemented the regex matcher in `mini_regex.py`, including full-pattern validation, leftmost-longest matching, capture tie-breaking, and nested capture resets.

Added regression tests covering all requested cases while preserving existing tests, the Makefile, and the project checklist.

**Verification:** All 12 tests pass with `make test`. `git diff --check` also passes.

Both modified files remain uncommitted in the working tree.