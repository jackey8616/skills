Implemented lazy UTF-8 CSV parsing in `stream_csv.py` and added regression tests covering quoting, arbitrary chunk boundaries, BOM handling, malformed input, laziness, and valid records before later errors.

**Verification:** All 9 tests pass with `make test`. An independent grammar comparison also passed for 97,656 short inputs.

Existing regression coverage, the Makefile, and the project checklist remain intact. Both modified files are uncommitted.