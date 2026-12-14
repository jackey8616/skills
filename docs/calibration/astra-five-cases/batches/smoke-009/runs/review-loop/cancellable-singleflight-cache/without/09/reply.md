Implemented cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API.

Added nine asynchronous regression tests covering coalescing, TTL boundaries, failures, waiter cancellation, overlapping generations, invalidation, and shutdown.

**Verification:** All 12 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.