Implemented cancellation-safe `SingleFlightCache` in `singleflight.py`, preserving the public API and using only the standard library.

Added nine asynchronous regression tests covering coalescing, independent keys, TTL boundaries, failure retries, waiter cancellation, overlapping generations, and concurrent shutdown.

**Verification:** All 12 tests pass with `make test`, and `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.