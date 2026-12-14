Implemented `dependency_plan` in `dependency.py` with input validation, lexicographically smallest scheduling, blocked-node reporting, and canonical shortest-cycle detection.

Added eight regression tests covering the requested cases, including the 80-node limit.

**Verification**
- All eight new tests failed against the base implementation.
- All 11 tests pass with `make test`.
- Exhaustive comparison passed for all 65,536 directed four-node graphs.

The existing tests, Makefile, and project checklist remain intact. Changes are uncommitted in the working tree.