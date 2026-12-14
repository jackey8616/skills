Implemented cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving the public API.

Added eight asynchronous regression tests covering coalescing, TTL boundaries, exception handling, waiter cancellation, invalidation, detached workers, and concurrent shutdown.

**Verification:** All 11 tests pass with `make test`, and `git diff --check` passes.

The existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.