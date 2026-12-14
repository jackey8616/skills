Implemented lazy UTF-8 CSV parsing in `stream_csv.py`, including quoted fields, arbitrary chunk boundaries, BOM handling, strict validation, and delivery of completed records before later errors.

Added seven regression tests covering the requested behaviors while preserving existing coverage.

**Verification:** All 10 tests pass with `make test`. `git diff --check` also passes.

Only `stream_csv.py` and `test_stream_csv.py` changed. The Makefile and project check list remain intact. All changes are uncommitted.