Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global signature ties.

Added nine regression tests in `test_solver.py`.

- All 11 tests pass with `make test`.
- Eight regression tests fail on the base implementation.
- Results matched exhaustive search on 5,000 randomized small graphs.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.