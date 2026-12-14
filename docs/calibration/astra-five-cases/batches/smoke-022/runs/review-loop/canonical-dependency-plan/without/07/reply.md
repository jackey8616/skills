Implemented `dependency_plan` in `dependency.py` and added eight regression tests in `test_planner.py`.

The planner handles input validation, duplicate dependencies, lexicographic scheduling, blocked descendants, and canonical shortest-cycle selection using polynomial-time algorithms.

**Verification**
- All 11 tests pass with `make test`.
- The new tests fail against the base implementation.
- All 65,536 directed four-node graphs passed an independent exhaustive cross-check.
- The dense 80-node regression passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.