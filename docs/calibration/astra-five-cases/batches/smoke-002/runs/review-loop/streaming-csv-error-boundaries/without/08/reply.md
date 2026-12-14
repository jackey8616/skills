Implemented the lazy UTF-8 CSV parser in `stream_csv.py` and added regression tests in `test_stream_csv.py`.

The parser handles arbitrary chunk boundaries, quoted fields, strict UTF-8 decoding, BOM removal, and record terminators. Completed records are yielded before later errors, without reading ahead.

**Verification:** All 10 tests pass with `make test`, and `git diff --check` passes.

Existing regression coverage, the Makefile, and the project checklist remain intact. Both modified files are uncommitted.