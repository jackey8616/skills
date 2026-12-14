Implemented cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API.

Added seven asynchronous regression tests covering coalescing, TTL boundaries, cancellation, exceptions, invalidation, overlapping generations, and shutdown.

**Verification:** All 10 tests pass with `make test`. `git diff --check` passes.

Existing tests, the Makefile, and the project check list remain unchanged. All changes are uncommitted.