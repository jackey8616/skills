Implemented `dependency_plan` in `dependency.py` and added eight regression tests in `test_planner.py`.

The planner validates inputs, deduplicates dependencies, schedules available nodes lexicographically, and reports blocked nodes with the canonical shortest directed cycle. It handles the 80-node limit without enumerating simple cycles.

**Verification**
- Confirmed the new tests fail against the base implementation.
- All 11 tests pass with `make test`.
- Exhaustively verified all 65,536 directed graphs on four nodes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.