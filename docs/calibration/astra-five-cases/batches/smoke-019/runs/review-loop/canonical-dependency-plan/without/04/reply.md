Implemented `dependency_plan` in `dependency.py` with lexicographically ordered scheduling, input validation, duplicate dependency handling, blocked-node reporting, and canonical shortest-cycle selection.

Added eight regression tests covering the requested cases, including a dense 80-node graph.

**Verification**
- All eight new tests failed against the base implementation.
- All 11 tests pass with `make test`.
- All 65,536 possible four-node directed graphs passed an independent exhaustive cross-check.
- `git diff --check` passes.

Only `dependency.py` and `test_dependency.py` were modified. Existing regression coverage, the Makefile, and the project check list remain intact. Changes are uncommitted.