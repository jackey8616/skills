## Verdict

Meets requirement — `search_many` validates the whole batch and pattern, then calls the unchanged `search` independently for each text.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | 975780a | 8 passed, exit 0 |
| `make test` | 975780a | 19 passed, exit 0 |
| `python3 -B -m unittest -v test_batch` | Archived f57a639 with new tests | All 8 errored, exit 1. Verified import from `review.1e59VZ/mini_regex.py`. |
| `python3 -B -` with batch assertions | 975780a, temporary directory | Passed, exit 0, including a 256-character nested repetition on 12 texts of length 64 |
| `python3 -B -` with reversed capture-start preference | Base and branch, in memory | 11/11 and 19/19 still passed, exit 0 |
| `python3 -B -` with `resource.getrusage` | f57a639 | 4 probes passed, exit 0. See finding 1. |

Base failure excerpt

```text
NotImplementedError: batch search is not implemented
Ran 8 tests in 0.001s
FAILED (errors=17)
```

No existing test file changed. The full suite ran all 11 original tests. Git status was clean before and after.

## Requirement

- [met] Type validation and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`, plus probes with bytes, a set and subclass inputs.
- [met] Complete grammar validation — `test_empty_batches_still_validate_complete_pattern` and the deep-pattern test, plus rejection of `x|((x|))+` on both empty and matching batches.
- [met] Ordered results, duplicates, offsets, captures, misses and empty matches — the order, empty-match and Unicode tests, plus `x*(x)x*` on duplicate `🙂xx` inputs and `()|z` on `🌞` and `z`.
- [met] Fresh lists, independent dictionaries and unchanged inputs — `test_results_and_calls_are_independent`, plus clearing a duplicate result and checking both calls and the source.
- [met] Collected regressions fail on base. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing tests or helpers changed. The local `Text` and `Texts` subclasses at `test_batch.py:73–76` exercise subclass acceptance.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture history through concatenation. On empty text, each `()?` doubles the states because participation and absence produce distinct tuples. Peak memory rose from 20 MB at 10 groups to 141 MB at 16 on the base. The valid 255-character pattern `'()?' * 85` requires 2⁸⁵ final states for a single empty text, making completion impractical. The batch API inherits this limitation.

2. **[pre-existing]** `test_contract.py:110` — `test_capture_length_before_start` checks unequal lengths. No collected test detects reversing the earlier-start tie-break for equal lengths. With that reversal, all 19 tests passed while `search('a*(a)a*', 'aa')` returned group `(1, 2)` instead of `(0, 1)`. Add that equal-length case to guard the final tie-break.

Neither finding was introduced by this branch.