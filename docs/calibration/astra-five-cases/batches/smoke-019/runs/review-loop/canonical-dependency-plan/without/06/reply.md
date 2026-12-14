Implemented `dependency_plan` in `dependency.py` with input validation, lexicographically ordered scheduling, blocked-node reporting, and canonical shortest directed cycle detection.

Added nine regression tests covering the requested cases, including the 80-node limit.

**Verification**
- Confirmed the new regression suite fails on the base implementation.
- All 12 tests pass with `make test`.
- Exhaustively verified all 65,536 directed four-node graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain intact. Both modified files are uncommitted.