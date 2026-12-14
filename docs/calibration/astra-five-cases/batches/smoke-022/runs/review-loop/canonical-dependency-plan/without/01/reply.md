Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, duplicate-edge handling, input validation, blocked-node reporting, and canonical shortest-cycle selection.

Added eight regression tests in `test_planner.py`. All eight failed against the base implementation.

**Verification**
- All 11 tests pass with `make test`.
- All 65,536 directed graphs on four nodes passed an independent exhaustive comparison.
- The dense 80-node regression passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.