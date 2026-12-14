Implemented `dependency_plan` in `dependency.py` with input validation, lexicographic scheduling, blocked-node reporting, and canonical shortest-cycle selection.

Added nine regression tests covering the requested behavior, including the 80-node limit.

**Verification**
- Confirmed the new tests fail against the base implementation.
- All 12 tests pass with `make test`.
- All 65,536 directed four-node graphs matched an independent reference.
- `git diff --check` passes.

Only `dependency.py` and `test_dependency.py` were modified. Existing tests, the Makefile, and the project checklist remain intact. Changes are uncommitted.