Implemented the lazy UTF-8 CSV parser in `stream_csv.py` and added regression tests in `test_stream_csv.py`.

The parser handles arbitrary chunk boundaries, quoting, BOM removal, strict UTF-8 validation, and record-by-record delivery before later errors.

**Verification:** All 7 tests pass with `make test`. The new tests also caught six deliberately introduced incorrect behaviors.

Existing tests, the Makefile, and the project checklist remain intact. Both modified files are uncommitted.