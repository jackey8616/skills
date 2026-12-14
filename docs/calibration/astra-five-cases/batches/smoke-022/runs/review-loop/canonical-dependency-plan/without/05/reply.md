Implemented `dependency_plan` in `dependency.py` and added nine regression tests in `test_dependency.py`.

The planner validates inputs, deduplicates dependencies, schedules the smallest available node, and reports blocked nodes with the canonical shortest directed cycle.

**Verification**
- All 12 tests pass with `make test`.
- New regressions fail against the base implementation.
- Exhaustive verification passed for all 65,536 directed graphs on four nodes.
- Dense 80-node graph test passes.

Existing tests, Makefile, and project checklist remain intact. Both modified files are uncommitted.