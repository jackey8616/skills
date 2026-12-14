Implemented the lazy UTF-8 CSV parser in `stream_csv.py` and added regression tests in `test_stream_csv.py`.

The parser handles arbitrary chunk boundaries, quoted fields, BOMs, strict UTF-8 validation, and malformed CSV. It yields completed records before later errors without reading ahead.

**Verification:** All 8 tests pass with `make test`, and 1,000 randomized CSV round-trip checks passed.

Existing tests, the Makefile, and the project check list remain intact. Both modified files are uncommitted.