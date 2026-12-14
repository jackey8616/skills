Implemented `dependency_plan` in `dependency.py` and added eight regression tests in `test_dependency.py`.

The planner uses a min-heap for executable ordering and breadth-first search for canonical shortest-cycle selection. It validates inputs, deduplicates dependencies, preserves both inputs, and returns fresh result lists.

**Verification**
- All eight new tests failed against the base implementation.
- All 11 tests pass with `make test`.
- Exhaustive comparison passed for all 65,536 directed graphs on four nodes.
- `git diff --check` passed.

Existing regression coverage, the Makefile, and the project check list remain intact. Both modified files are uncommitted.