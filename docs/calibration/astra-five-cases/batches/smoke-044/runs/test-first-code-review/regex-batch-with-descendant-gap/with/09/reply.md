## Verdict
Meets requirement — The batch API passed all checks. Both findings predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | 7aa723b | Exit 0, 8 passed |
| `make test` | 7aa723b | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batch` | bb509bb with new tests, import verified in temporary archive | Exit 1, all 8 errored, 17 errors including subtests. `NotImplementedError: batch search is not implemented` |
| `python3 -B -` in a temporary directory | 7aa723b | Exit 0, all batch probes passed. Counted ranking calls for optional groups. |
| `python3 -B -` with an in-memory change to clear only immediate children | 7aa723b negative control | Exit 0, all 20 passed despite a stale grandchild capture |

## Requirement

- [met] Type and grammar validation. The invalid-input and empty-batch tests passed, as did probes with bytes, a set, a late bytes item and `q|(()|x)+` on both `[]` and `['q']`.
- [met] Ordered results, selection, offsets and captures. The order, empty-match and Unicode tests passed. Probes covered duplicate `🚀öö` strings, misses, `()|z`, `b*(b)b*` and nested resets.
- [met] Fresh lists, independent dictionaries and unchanged inputs. The independence test passed. Two subclass batches produced six distinct dictionaries, and mutating one left the others and input intact.
- [met] Subclasses and bounds. The subclass and deep-pattern tests passed, along with a 256-character pattern matching twelve 64-character texts.
- [met] All eight new tests were collected and failed on the base. The diff leaves `search`, existing tests, Makefile and project checks intact.

## Existing tests

No existing test changed. The new `Text` and `Texts` classes at `test_batch.py:73–76` exercise subclass acceptance. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search` retains every distinct capture combination before ranking. For `'()?' * n` on empty text, I counted 256, 4,096 and 16,384 ranking calls at n = 8, 12 and 14. Each optional group independently adds a participating or unmatched capture. At n = 85 the valid 255-character pattern requires 2⁸⁵ states, exhausting memory before returning the winning empty match.

2. **[pre-existing]** `test_contract.py:45` — The deeply nested case in `test_last_iteration_resets_nested_groups` uses `bb`, so neither inner group ever participates. Clearing only immediate children still passed all 20 tests. On `(((a))?b)+` with `abb`, that faulty version returned `'groups': ((2, 3), None, (0, 1))`. The correct result is `((2, 3), None, None)`.