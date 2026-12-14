Implemented cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving its public API.

Added eight asynchronous regression tests covering coalescing, TTL boundaries, independent keys, failure retries, waiter cancellation, overlapping generations, and concurrent shutdown.

**Verification:** All 11 tests pass with `make test`. `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.