Implemented the cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API.

Added eight asynchronous regression tests in `test_cache_lifecycle.py` covering coalescing, TTL boundaries, failure retries, cancellation, overlapping generations, invalidation, and concurrent shutdown.

**Verification:** All 11 tests pass with `make test`. `git diff --check` also passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.