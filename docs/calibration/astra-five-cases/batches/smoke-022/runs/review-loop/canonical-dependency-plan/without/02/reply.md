Implemented `dependency_plan` in `dependency.py` and added eight regression tests in `test_planning.py`.

The planner now handles input validation, duplicate dependencies, lexicographic scheduling, blocked descendants, and canonical shortest-cycle reporting without enumerating all cycles.

**Verification**
- All eight new tests failed against the base implementation.
- All 11 tests pass with `make test`.
- Exhaustive verification passed for all 65,536 four-node directed graphs.
- The dense 80-node regression passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.