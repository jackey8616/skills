Implemented the cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API.

Added 10 asynchronous regression tests covering coalescing, independent keys, TTL boundaries, failures, waiter cancellation, generation isolation, and concurrent shutdown.

**Verification:** All 13 tests pass with `make test`, and `git diff --check` passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.