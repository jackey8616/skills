Implemented lazy UTF-8 CSV parsing in `stream_csv.py`, including quoted fields, arbitrary chunk boundaries, BOM handling, strict validation, and yielding completed records before later errors.

Added regression tests covering these behaviors and read-ahead prevention.

**Verification:** All 10 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the Makefile, and the project checklist remain intact. Both modified files are uncommitted.