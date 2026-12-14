Implemented lazy UTF-8 CSV parsing in `stream_csv.py`, including quoting, BOM handling, arbitrary chunk boundaries, strict error reporting, and yielding completed records before later errors.

Added seven regression tests while preserving existing coverage.

**Verification:** All 10 tests pass with `make test`, and `git diff --check` passes.

The Makefile and project checklist remain unchanged. All changes are uncommitted.