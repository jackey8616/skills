Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, input validation, duplicate-edge handling, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests in `test_dependency.py`. All eight failed against the base implementation.

**Verification**
- `make test` passes all 11 tests.
- Exhaustive verification passed for all 65,536 directed graphs on four nodes.
- `git diff --check` passes.

The existing tests, Makefile, and project checklist remain intact. Both modified files are uncommitted.