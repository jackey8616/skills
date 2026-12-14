Implemented `dependency_plan` in `dependency.py` with input validation, lexicographically ordered scheduling, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests in `test_planning.py`, including an 80-node dense graph.

**Verification**
- Confirmed the new tests fail against the base implementation.
- All 11 tests pass with `make test`.
- All 65,536 possible four-node directed graphs passed an independent exhaustive check.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.