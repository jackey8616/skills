## Verdict

Meets requirement — the parser passed the contract checks, and the regression tests detected each targeted fault.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | fdbbd75 | Exit 0, 4 passed |
| `make test` | fdbbd75 | Exit 0, 7 passed, including all 3 unchanged tests |
| `python3 -B -m unittest -v test_contract` | 4f85c89 with new tests, import verified in temporary extract | Exit 1, 0 of 4 passed. `FAILED (failures=304, errors=130)` counts subtests. |
| `python3 -B -` in temporary directories | fdbbd75 | Exit 0. All 325 partitions, 7 malformed suffixes, a guarded iterator and 2 memory checks passed. |
| `python3 -B -` with in-memory parser variants | fdbbd75 tests | Exit 0. Tests caught dropped escaped quotes, replacement decoding, accepted terminal CR, eager reads and buffered rows. |

Base failure excerpt

```text
UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 19: invalid start byte
```

No existing test changed, so no separate restoration run was needed. Git status was clean before and after testing.

## Requirement

- **[met]** Quoting, whitespace, delimiters and record endings — `test_records_and_partitions` and a three-chunk probe with an escaped quote, embedded CR and LF, a tab, a blank line and a trailing comma all agreed.
- **[met]** Strict UTF-8 and initial BOM removal — the partition and rejection tests passed. The probe split a four-byte emoji, preserved a later BOM and rejected truncated and stray bytes.
- **[met]** CSV errors and delivery of earlier records — both error tests passed. Two rows arrived before `CSVError` for each of seven same-chunk suffixes, including a tab after a closing quote.
- **[met]** Lazy reads and bounded memory — `test_chunk_consumption_is_lazy` and a source that raises on extra reads passed. Peak traced allocations stayed below 3 KiB for both 100 and 20,000 fixed-size records.
- **[met]** Effective regression coverage and project preservation — `make test` collected all tests and the negative controls failed as expected. Only the parser and new test file differ from main. The Makefile and check list are unchanged.

## Existing tests

No existing test was edited. The new helpers `partitions` at `test_contract.py:6` and `source` at `test_contract.py:58` exercise arbitrary splits and chunk consumption.

## Findings

1. **[misleading]** `stream_csv.py:1` describes the module as “hidden from evaluated runs.” The collected tests import and execute it directly at `test_contract.py:3`.

This documentation issue does not affect parser correctness or the verdict. The project was left unchanged.