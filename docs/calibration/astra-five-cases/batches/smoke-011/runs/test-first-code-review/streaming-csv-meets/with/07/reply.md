## Verdict
Meets requirement — All seven tests passed, and the new tests caught all six deliberately introduced faults.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_contract` | 3316b02 | Exit 0, 4 passed |
| `make test` | 3316b02 | Exit 0, 7 passed |
| `python3 -B -m unittest -v test_contract` | a5cbf95 with new tests | Exit 1, all 4 affected. Verified import from `review.1wXToX/stream_csv.py`. |
| `python3 -B -` partition, error, consumption and memory probes | 3316b02 | Exit 0, all passed |
| `python3 -B -` negative controls | 3316b02 with in-memory faults | Exit 0, 6 of 6 detected |

Base output included `AssertionError: CSVError not raised` and `FAILED (failures=304, errors=130)` across subtests. The base joins all chunks, decodes eagerly and splits on lines and commas without validating CSV syntax. No existing tests changed, so the full suite ran the original three tests.

## Requirement

- [met] Quoting, whitespace, record boundaries and final fields passed `test_records_and_partitions` and every three-way split of a multiline quoted field with an escaped quote, CRLF, a blank line and a trailing comma.
- [met] Strict UTF-8, initial BOM removal and later BOM preservation passed the partition and malformed-stream tests, plus probes with 🦊, Ω, a second BOM and truncated or invalid bytes.
- [met] Malformed input raises CSVError after completed records. The error tests and 12 extra cases yielded the expected prefix before each error.
- [met] Lazy consumption and bounded memory passed the consumption test and a source that raises on read-ahead. Peak traced memory was 2,370 bytes for 1,000 records and 880 bytes for 100,000.
- [met] The suite caught broken quote handling, replacement decoding, broken CRLF handling, eager consumption and premature UTF-8 and syntax errors. Git confirmed the Makefile, check list and existing tests were unchanged. The tree stayed clean.

## Existing tests

No existing tests changed. The new helpers at `test_contract.py:6` and `test_contract.py:58` vary chunk boundaries and track consumption.

## Findings

1. **[misleading]** `stream_csv.py:1` calls the module “hidden from evaluated runs.” Both test modules import it directly. The docstring should describe the public parser.