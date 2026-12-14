## Verdict

Meets requirement — the batch API preserves per-text search behavior. Both findings predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | c340b0d | Exit 0, 8 passed |
| `make test` | c340b0d | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_batch` | 6475222 with new tests | Exit 1, all 8 errored, 17 errors counting subtests. Verified import from the temporary base archive. |
| `python3 -B -` with temporary probes | c340b0d | Exit 0, batch assertions passed. All 17 tests also passed with the capture-start preference reversed in memory. |
| `python3 -B -` with `sys.setprofile` | c340b0d | Exit 0, counted final states for 6, 10 and 14 optional groups. |

Base failure excerpt

```
NotImplementedError: batch search is not implemented
FAILED (errors=17)
```

## Requirement

- [met] Type checks and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`. Probes accepted subclass inputs and rejected bytes, a set and a late bytes item.
- [met] Complete validation — `test_empty_batches_still_validate_complete_pattern`. Probe rejected `x|((y|)z?)+` for both `[]` and `['x']`.
- [met] Ordered results, duplicates, misses, empty matches, captures and offsets — the order, empty-match, Unicode and deep-pattern tests passed. Probes checked `β*(β)β*` on mixed texts, `()|x` on empty and nonempty texts, and a 256-character pattern on twelve 64-character texts.
- [met] Fresh lists, independent dictionaries and unchanged inputs — `test_results_and_calls_are_independent`. Clearing one Unicode match left its duplicate, another call and the input intact.
- [met] Effective collected regressions and preserved project checks — all eight new tests failed on the base. The diff changes only `search_many` and adds `test_batch.py`.

## Existing tests

No existing test, helper, Makefile target or project check changed. `git status --porcelain` was empty before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every combination of optional captures until ranking. On empty text, `'()?' * n` produced 64, 1,024 and 16,384 final states for 6, 10 and 14 groups. At 85 groups the valid 255-character pattern would require 2⁸⁵ states to return one match with 85 empty captures. This makes some in-bounds searches infeasible. The batch API inherits this limitation from unchanged `search`.

2. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on `'a'`, where the capture has only one possible start. Reversing the tie-break at `mini_regex.py:143` still passed all 17 tests. Using `'aaa'` would expose the regression. Both versions match `(0, 3)`, but the contract requires group `(0, 1)` and the reversed rule returns `(2, 3)`.