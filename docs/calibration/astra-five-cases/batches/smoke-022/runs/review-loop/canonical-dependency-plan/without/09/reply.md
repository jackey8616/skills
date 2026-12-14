Implemented `dependency_plan` in `dependency.py` with lexicographic scheduling, input validation, duplicate-edge handling, blocked-node reporting, and canonical shortest-cycle selection.

Added eight regression tests covering the requested cases, including the 80-node bound.

**Verification**
- All eight new tests failed against the base implementation.
- All 11 tests pass with `make test`.
- Exhaustively verified all 65,536 directed graphs on four nodes.
- `git diff --check` passes.

The Makefile, project checklist, and existing tests remain intact. Both modified files are uncommitted.