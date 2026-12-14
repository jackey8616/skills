Implemented the exact, deterministic length-limited solver in `codebook.py`, including global lexicographic tie-breaking, canonical codewords, and arbitrary-precision integer costs.

Added nine regression tests in `test_solver.py`. All 11 collected tests pass with `make test`. Eight failed against the base implementation, confirming regression coverage. An additional 117 cases passed completeness, prefix-free, cost, and determinism checks.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.