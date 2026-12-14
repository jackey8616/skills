Implemented lazy UTF-8 CSV parsing in `stream_csv.py` and added regression tests in `test_streaming.py`.

The parser handles arbitrary chunk boundaries, quoted fields, BOMs, strict UTF-8 validation, and malformed CSV. It yields completed records before later errors without reading ahead.

**Verification:** All 9 tests pass with `make test`, plus 1,000 randomized round-trip checks.

Existing tests, the Makefile, and the project check list remain unchanged. All changes are uncommitted.