Implemented the cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API.

Added eight asynchronous regression tests covering coalescing, TTL boundaries, failures, cancellation, invalidation, detached workers, and concurrent shutdown.

**Verification:** All 11 tests pass with `make test`. `git diff --check` also passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.