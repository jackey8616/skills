Implemented `dependency_plan` in `dependency.py` and added nine regression tests in `test_planner.py`.

The planner handles input validation, duplicate dependencies, lexicographic scheduling, blocked descendants, and canonical shortest-cycle selection without enumerating cycles.

**Verification**
- All 12 tests pass with `make test`.
- The new tests fail against the base implementation.
- All 65,536 possible four-node directed graphs passed an independent correctness check.
- `git diff --check` passes.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.