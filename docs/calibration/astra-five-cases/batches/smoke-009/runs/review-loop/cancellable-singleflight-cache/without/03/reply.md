Implemented the cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API and using only the standard library.

Added nine asynchronous regression tests in `test_cache_lifecycle.py` covering coalescing, TTL boundaries, cancellation, exceptions, invalidation, overlapping generations, and concurrent shutdown.

**Verification:** All 12 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the Makefile, and the project check list remain unchanged. All changes are uncommitted.