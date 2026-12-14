Implemented the JSON merge-patch engine in `mergepatch.py` using an explicit stack, with recursive object merging, null deletion, array replacement, and fully independent output containers.

Added 11 regression tests covering the requested behaviors, including shared references, exact boolean types, JSON subclasses, and nesting 2,200 containers deep without changing the recursion limit.

**Verification:** All 14 tests pass with `make test`, and `git diff --check` passes. The original implementation failed the new regression suite.

Existing tests and project checks are intact. Changes remain uncommitted.