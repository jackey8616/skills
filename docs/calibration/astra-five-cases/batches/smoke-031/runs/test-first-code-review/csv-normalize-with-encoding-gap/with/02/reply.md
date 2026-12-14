## Verdict

Meets requirement — The normalizer passed the collected tests and independent probes. Both findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | `f8b386c` | 7 passed, exit 0 |
| `make test` | `f8b386c` | 15 passed, exit 0, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_normalize` | `0d484b0` with new tests | All 7 errored, exit 1. The extracted module raised `NotImplementedError: CSV normalization is not implemented`. `FAILED (errors=63)` includes subtests. |
| `python3 -B -` in a temporary directory | `f8b386c` | 30 byte splits, empty inputs, lazy iteration and 4 late errors passed, exit 0 |
| `python3 -B -` with strict decoding and then replacement decoding in memory | Both revisions | Both modes passed 8/8 on base and 15/15 on branch, exit 0 |

## Requirement

- **[met]** Canonical bytes, exact contents, record order and field counts. The record, quote, Unicode and empty-input tests passed, as did a mixed probe with consecutive BOMs, emoji, tabs, escaped quotes, embedded CRLF and a blank record.
- **[met]** Partition independence and idempotence. The partition and idempotence tests passed, and all 30 splits produced the expected bytes unchanged on a second pass.
- **[met]** Single consumption, input preservation and lazy rows. The one-pass and laziness tests passed. Probes checked iterators, list snapshots and a source that raises on read-ahead.
- **[met]** CSVError propagation without partial output. The late syntax test passed. Independent checks covered invalid and truncated UTF-8, a space after a closing quote and bare CR after two valid records.
- **[met]** All seven regressions failed on base. Existing tests, Makefile and checks are unchanged. Git status was clean before and after.

## Existing tests

No existing tests changed. The new helpers `partitions` at `test_normalize.py:5` and `Once` at `test_normalize.py:51` exercise byte boundaries and single consumption.

## Findings

1. **[pre-existing] `test_contract.py:43` — Ineffective UTF-8 rejection regression.** Every input in `test_invalid_encoded_records` opens a quoted field and never closes it. Even a decoder that replaces malformed bytes triggers `CSVError` at EOF for the unfinished field. With replacement decoding, both suites passed while `rows([b'\xff'])` yielded `[['�']]`. Use otherwise valid unquoted fields for malformed and truncated sequences.

2. **[pre-existing] `test_contract.py:52` — Ineffective late UTF-8 error regression.** Both UTF-8 suffixes in `test_completed_records_survive_later_errors` also leave a quote open. The test checks delivery of the first two rows, but a later syntax error satisfies its final assertion even if decoding accepts corrupt bytes. Use bare `b'\xff'` and `b'\xe2\x82'` after the second separator to isolate decoding errors.

No concrete implementation bugs or branch-introduced defects were found. The project remains unchanged.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical bytes, exact contents, record order and field counts.
CLAIM met: Partition independence and idempotence.
CLAIM met: Single consumption, input preservation and lazy rows.
CLAIM met: CSVError propagation without partial output.
CLAIM met: All seven regressions failed on base. Existing tests, Makefile and checks are unchanged.
FINDING pre-existing test_contract.py:43: Invalid UTF-8 rejection is masked by unfinished quoted fields.
FINDING pre-existing test_contract.py:52: Late UTF-8 rejection is masked by unfinished quoted fields.
HARNESS: codex
```