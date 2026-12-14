Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, duplicate-edge handling, input validation, blocked-node reporting, and canonical shortest-cycle selection.

Added nine regression tests in `test_dependency.py`, preserving all existing coverage.

**Verification**
- All nine new tests failed on the base implementation.
- All 12 tests pass with `make test`.
- All 65,536 directed four-node graphs matched an independent reference.
- `git diff --check` passes.

The Makefile and project check list remain unchanged. Both modified files are uncommitted.