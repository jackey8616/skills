Implemented lazy UTF-8 CSV parsing in `stream_csv.py` and added regression tests in `test_streaming.py`.

The parser handles arbitrary chunk boundaries, quoting, BOM removal, strict UTF-8 validation, and malformed CSV. Completed records are yielded before later errors, without reading ahead.

All 7 tests pass with `make test`. Existing tests, the Makefile, and the project checklist remain unchanged. Changes are uncommitted.