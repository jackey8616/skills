Implemented the lazy UTF-8 CSV parser in `stream_csv.py`, including strict validation, quoted fields, BOM handling, arbitrary chunk boundaries, and yielding completed records before later errors.

Added six regression tests while preserving existing coverage, the Makefile, and the project checklist.

**Verification:** All 9 tests pass with `make test`, along with 1,000 randomized CSV round-trip checks.

Both modified files remain uncommitted in the working tree.