Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, duplicate-edge handling, input validation, blocked-node reporting, and canonical shortest-cycle detection.

Added 10 regression tests in `test_planner.py`, including dense 80-node coverage.

**Verification**
- All 13 tests pass with `make test`.
- Confirmed new regressions fail against the base implementation.
- Exhaustively verified all 65,536 directed graphs on four nodes against an independent reference.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.