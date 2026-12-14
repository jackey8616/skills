Implemented the exact, deterministic length-limited prefix-code solver in `codebook.py` using polynomial-time binary package-merge with exact integer arithmetic and global lexicographic tie-breaking.

Added eight regression tests in `test_solver.py` covering all requested behaviors.

**Verification**
- Confirmed the new suite fails on the base implementation.
- All 10 tests pass with `make test`.
- Additional checks passed for every feasible multi-symbol size and length-limit pair.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.