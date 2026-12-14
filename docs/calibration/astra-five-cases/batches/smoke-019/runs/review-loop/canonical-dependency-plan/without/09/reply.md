Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, input validation, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests while preserving existing coverage, the Makefile, and the project checklist.

**Verification**
- All eight new tests fail on the base implementation.
- All 11 tests pass with `make test`.
- All 65,536 directed graphs on four nodes match an independent reference.
- `git diff --check` passes.

Changes remain uncommitted in `dependency.py` and `test_dependency.py`.