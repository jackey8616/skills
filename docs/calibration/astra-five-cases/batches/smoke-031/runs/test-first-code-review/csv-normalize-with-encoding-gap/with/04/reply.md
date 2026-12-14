## Verdict

Meets requirement — All seven new tests passed on the branch and failed on the base. I found two pre-existing test gaps and no implementation bugs in either API.

MEETS

## Findings

1. **[pre-existing]** `test_contract.py:43` — Every input in `test_invalid_encoded_records` starts a quoted field and leaves it open. Even if decoding accepts invalid bytes or drops a truncated sequence, the unfinished field raises the expected `CSVError`. Use otherwise valid CSV such as `b'x,\xff'` and `b'x,\xe2\x82'` to isolate decoding.

2. **[pre-existing]** `test_contract.py:52` — Both UTF-8 suffixes in `test_completed_records_survive_later_errors` also leave an open quote. The test checks delivery of the two earlier records, but a syntax error at EOF can satisfy the final assertion even when decoding silently accepts bad bytes. Use unquoted suffixes such as `b'\xff'` and `b'\xe2\x82'` after the two records.

Both gaps survived two independent controls. **All 15 tests passed with replacement decoding and again with decoder finalization disabled.** Both variants silently parsed `b'k\xe2\x82'` as `[['k']]`. The actual parser raised `CSVError` on malformed and truncated UTF-8 in separate probes.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | 08d9f43 | Exit 0, 7 passed |
| `make test` | 08d9f43, including all 8 unchanged tests | Exit 0, 15 passed |
| `python3 -B -m unittest -v test_normalize` | Archived b725a1e, verified local import | Exit 1, all 7 errored, 63 errors including subtests. `NotImplementedError: CSV normalization is not implemented` |
| `python3 -B -` in a temporary directory | Working tree | 30 splits, empty inputs, late errors and lazy reads passed. A subsequent control redefined `CSVError`, invalidating that run (exit 1). |
| `python3 -B -` with stable exception identity | Two in-memory decoder variants | Exit 0, 15 passed per variant |

## Requirement

- [met] Canonical UTF-8 bytes, quoting, LF endings, field contents, counts and order — records, quotes and Unicode tests plus a mixed three-record probe with a retained BOM, tab, emoji, comma, quote, CR and blank line.
- [met] Empty and BOM-only streams, partition independence and idempotence — corresponding normalization tests plus empty chunks around a split BOM and bytewise renormalization at all 30 input splits.
- [met] One pass without mutation — the one-pass test and a list that rejects a second iteration, checked against its original contents.
- [met] Propagate errors without partial output and preserve lazy reads — late syntax and laziness tests plus invalid and truncated UTF-8, bare CR and text after a quote following two valid records. A guarded source yielded both CRLF records without another read.
- [met] Effective collected regressions and intact checks — verified against the base and branch diff.

## Existing tests

No existing tests, Makefile targets or project checks changed. The new `partitions` helper at `test_normalize.py:5` exercises byte splits and `Once` at `test_normalize.py:51` guards single-pass consumption.

**The project remains unchanged.** Git status was clean before and after testing.