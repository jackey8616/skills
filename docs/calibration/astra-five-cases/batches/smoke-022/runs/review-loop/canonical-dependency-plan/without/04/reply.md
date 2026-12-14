Implemented `dependency_plan` with lexicographic scheduling, duplicate-edge handling, input validation, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests, all of which fail on the base implementation.

**Verification**
- All 11 tests pass with `make test`.
- All 65,536 directed four-node graphs passed exhaustive verification.
- The dense 80-node regression passes.
- `git diff --check` passes.

Only `dependency.py` and `test_dependency.py` changed. The existing regression coverage, Makefile, and project check list remain intact. Changes are uncommitted.