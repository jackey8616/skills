## Verdict
Meets requirement — The batch API passed the independent checks. Both findings predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 6b43d04 | Exit 0, 8 passed |
| `make test` | 6b43d04 | Exit 0, 19 passed, including all 11 unchanged base tests |
| `python3 -B -m unittest test_batch` | 579ae8b with new tests | Exit 1, 8 tests, 17 errors including subtests. Traceback confirmed the extracted base stub at `review.da9PDp/mini_regex.py:156` |
| `python3 -B -` with project on PYTHONPATH | 6b43d04, temporary directory | Exit 0, batch probes passed |
| `python3 -B -` with in-memory ranking changes and state counts | 6b43d04, temporary directories | Exit 0 on bounded runs. Interrupted the 85-group probe, exit 130 |

Base failure excerpt

```text
NotImplementedError: batch search is not implemented
Ran 8 tests in 0.001s
FAILED (errors=17)
```

## Requirement

- [met] Type validation and subclasses — the type and bounds tests plus probes with bytes, a set, a late bytes item and ordinary subclasses passed.
- [met] Full grammar validation — the empty-batch and deep-pattern tests passed. `x|((z|))+` raised `PatternError` for both `[]` and `['x', 'z']`.
- [met] Ordered per-text matches, duplicates, offsets, captures, misses and empty matches — the order, empty-match and Unicode tests passed, as did probes with `.*(β).*`, `()|z` and a 256-character nested pattern over twelve 64-character texts.
- [met] Fresh lists, independent dictionaries and unchanged inputs — the independence test and a two-call mutation probe with duplicate Unicode texts passed.
- [met] Effective collected regressions — all eight new tests passed on the branch and failed against the base stub. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing tests were edited. The two local subclasses in `test_batch.py:73` exercise the explicit subclass requirement. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture combination until ranking. On empty text, `'()?' * n` independently sets each group to `None` or `(0, 0)`. I measured 256, 1,024 and 4,096 final states for 8, 10 and 12 groups. The valid 255-character case requires 2⁸⁵ states to return one empty match, making it impractical to complete. This affects single searches and carries through to batches.

2. **[pre-existing]** `test_contract.py:110` — `test_capture_length_before_start` checks unequal lengths. No collected test protects the earlier start for equal lengths. Reversing that preference at `mini_regex.py:143` passed all 19 tests but made `a*(a)a*` on `aa` capture `(1, 2)` instead of `(0, 1)`. Deferring start comparisons until after later groups’ lengths also passed all 19. For `a*(a)(b?)b*.*` on `aab`, that change incorrectly favors the second group’s longer capture over the first group’s earlier start.