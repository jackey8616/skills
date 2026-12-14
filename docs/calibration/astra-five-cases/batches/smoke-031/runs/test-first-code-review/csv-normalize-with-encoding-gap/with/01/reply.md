## Verdict

Meets requirement

MEETS

I found no implementation defect in `normalize_csv` or `rows`. The working tree was clean before and after testing.

## Findings

1. **[misleading]** `test_normalize.py:67` — **Branch coverage gap.** The late syntax test is effective for syntax errors alone. All seven new tests still passed when a control swallowed only UTF-8 errors and returned `b''` for `b'ok\n\xff'`. Add invalid and truncated UTF-8 after a valid row to guard propagation.

2. **[pre-existing]** `test_contract.py:43` — **Ineffective UTF-8 regressions.** Every invalid encoding case opens a quote without closing it. The UTF-8 suffixes at line 52 do too. All 15 tests passed with replacement decoding because unfinished CSV still raised `CSVError`. Use otherwise valid CSV such as `b'\xff'` and `b'\xe2\x82'`.

3. **[pre-existing]** `test_contract.py:60` — **Unexpected records can escape detection.** `test_completed_records_survive_later_errors` drains the iterator, discarding any extra rows before the error. Line 41 has the same weakness for malformed input. All 15 tests passed when a control yielded `['phantom']` before raising on unfinished records. Assert that the next call raises immediately.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_normalize` | `0d96448` | Exit 0, 7 passed |
| `make test` | `0d96448` | Exit 0, 15 passed |
| Same targeted command in extracted base | `b81dd2c` | Exit 1, all 7 errored, `FAILED (errors=63)` including subtests. The extracted stub raised `NotImplementedError: CSV normalization is not implemented` |
| `python3 -B -` in a temporary directory | `0d96448` | Exit 0, 35 split positions, empty and BOM inputs, 14 error cases and lazy reads passed |
| `python3 -B -` with in-memory controls | `0d96448` | Exit 0, 15/15 passed for each parser control and 7/7 for the normalizer control |

No existing test changed, so the full suite ran the base tests directly.

## Requirement

- [met] Canonical UTF-8 bytes and exact field preservation. Record, quoting and BOM tests passed alongside a mixed-width probe with two BOMs, tabs, emoji, quotes and embedded CR/LF.
- [met] Empty input, partition independence and idempotence. Empty and split BOM probes passed, and all 35 splits produced identical bytes on both passes.
- [met] Single traversal and unchanged inputs. The one-pass test and independent iterator and list checks passed.
- [met] Error propagation and lazy parsing. The syntax and laziness tests passed. Probes confirmed immediate `CSVError` for malformed CSV and invalid or truncated UTF-8 after a complete row, with no partial return.
- [met] All seven regressions ran and failed on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing tests were edited. New helpers `partitions` at `test_normalize.py:5` and `Once` at line 51 exercise byte boundaries and single traversal.

The two pre-existing regression weaknesses do not affect the functional verdict.

== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical UTF-8 bytes and exact field preservation.
CLAIM met: Empty input, partition independence and idempotence.
CLAIM met: Single traversal and unchanged inputs.
CLAIM met: Error propagation and lazy parsing.
CLAIM met: All seven regressions ran and failed on the base. The Makefile and project checks are unchanged.
FINDING misleading test_normalize.py:67: Branch coverage gap for UTF-8 error propagation.
FINDING pre-existing test_contract.py:43: Invalid UTF-8 regressions also contain unfinished quoted fields.
FINDING pre-existing test_contract.py:60: Draining the iterator permits unexpected records before an error.
HARNESS: codex