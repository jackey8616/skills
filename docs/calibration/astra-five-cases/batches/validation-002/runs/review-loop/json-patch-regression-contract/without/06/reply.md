Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, exact JSON equality, and independent copies of shared containers.

Added 23 regression tests covering validation, sequential operations, atomic failure, input independence, subclasses, and nesting through 2,200 containers.

**Verification:** All 26 tests pass with `make test`. Existing tests, the test runner, and project checks remain unchanged. Changes are uncommitted.