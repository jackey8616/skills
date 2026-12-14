Implemented cancellation-safe `SingleFlightCache` while preserving its public API.

Added nine asynchronous regression tests covering coalescing, TTL boundaries, failures, waiter cancellation, generation isolation, and concurrent shutdown.

**Verification:** All 12 tests pass with `make test`. `git diff --check` passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.