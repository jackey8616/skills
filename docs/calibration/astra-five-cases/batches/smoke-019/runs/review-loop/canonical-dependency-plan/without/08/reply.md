Implemented `dependency_plan` in `dependency.py` with input validation, lexicographic scheduling, duplicate-edge handling, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests covering the requested cases, including a dense 80-node graph.

- Confirmed the new tests fail on the base implementation.
- All 11 tests pass with `make test`.
- `git diff --check` passes.

Existing regression coverage, the Makefile, and the project checklist remain intact. Both modified files are uncommitted.