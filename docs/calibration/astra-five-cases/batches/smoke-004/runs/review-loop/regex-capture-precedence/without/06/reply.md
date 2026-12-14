Implemented the regex matcher in `mini_regex.py`, including full-pattern validation, leftmost-longest matching, capture tie-breaking, and repeated-group resets.

Added regression coverage in `test_regex_rules.py`. All 11 tests pass with `make test`, including the original tests. Boundary checks for deeply nested patterns also passed.

The Makefile and project checklist remain unchanged. All changes are uncommitted.