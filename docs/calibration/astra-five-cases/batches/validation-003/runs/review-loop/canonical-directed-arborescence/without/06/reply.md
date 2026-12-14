Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer tie-breaking.

Added eight regression tests covering the requested behavior, including nested cycles, global signature ties, validation, input preservation, and fresh results.

**Verification**
- All eight new tests failed against the base implementation.
- All 10 tests pass with `make test`.
- 5,000 randomized small graphs matched exhaustive search.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.