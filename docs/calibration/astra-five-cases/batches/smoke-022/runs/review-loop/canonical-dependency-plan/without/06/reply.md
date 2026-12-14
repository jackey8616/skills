Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, duplicate-edge handling, input validation, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests in `test_dependency.py`, including an 80-node dense graph.

**Verification**
- All 11 tests pass with `make test`.
- New regression tests exposed failures in the base implementation.
- Exhaustively verified all 65,536 directed four-node graphs.
- `git diff --check` passes.

Existing regression coverage, the Makefile, and the project check list remain intact. All changes are uncommitted.