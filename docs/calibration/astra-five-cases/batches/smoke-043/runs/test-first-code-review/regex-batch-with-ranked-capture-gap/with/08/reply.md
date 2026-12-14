## Verdict

MEETS

All eight new batch tests pass on the branch and fail on the base. I found no implementation defects introduced by this branch. The three findings below predate it and do not affect the batch API verdict.

## Findings

1. **[pre-existing] `mini_regex.py:87` — Exponential memory consumption in `search.evaluate`.** Each optional empty capture in `search('()?' * 85, '')` can be absent or participating, yielding 2⁸⁵ distinct final states for a valid 255-character pattern. This exceeds practical memory. On the base, measured peak allocations grew from 418,135 to 1,602,567 to 6,480,821 bytes for 8, 10 and 12 groups respectively. I stopped at 12.

2. **[pre-existing] `test_contract.py:110` — Earlier capture-start tie-breaking is unprotected.** `test_capture_length_before_start` checks unequal lengths. Reversing the earlier-start rule for equal-length captures in memory left all 19 tests passing, even though `search('a*(a)a*', 'aa')` incorrectly captured `(1, 2)` instead of `(0, 1)`.

3. **[pre-existing] `test_contract.py:42` — Nested capture resetting is incompletely tested.** `test_last_iteration_resets_nested_groups` misses a skipped group containing another capture. A modified matcher clearing only immediate children passed all 19 tests. For `search('(((a))?b)+', 'abb')`, that modification incorrectly retained `(0, 1)` for group 3. Both groups 2 and 3 should be `None`.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | `201952e` | Exit 0, 8 passed |
| `make test` | `201952e` | Exit 0, 19 passed |
| `python3 -B -m unittest test_batch` | Archived base `5fd3b5f`, import verified | Exit 1, all 8 tests errored |
| `python3 -B -` with independent batch probes | `201952e` | Exit 0, all probes passed |
| `python3 -B -` with in-memory matcher mutations and test discovery | `201952e` | All 19 tests passed with each regression described in findings 2 and 3 |
| `python3 -B -` with memory measurements and reversed tie-break | `5fd3b5f` | Exit 0, all 11 existing tests passed with reversed tie-break |

The base run produced the expected failure:

```text
NotImplementedError: batch search is not implemented
```

```text
Ran 8 tests in 0.001s

FAILED (errors=17)
```

The error count includes subtests.

## Requirement

- **[met] Input validation and subclasses.** Tests and independent probes covered invalid argument types, invalid later list entries, and ordinary string and list subclasses.
- **[met] Complete pattern validation.** The empty-batch test and an independent probe with `b|((x|))+` raised `PatternError` for both `[]` and `['b']`.
- **[met] Ordered per-text matches.** Tests and probes confirmed duplicates, misses, empty matches, Unicode offsets, capture tuples and match selection.
- **[met] Result independence and input preservation.** Identity checks and mutation probes confirmed fresh lists, independent match dictionaries and unchanged input.
- **[met] Documented bounds.** Boundary tests passed, including an independent probe combining a 256-character pattern, 127 nested captures and 12 strings of length 64.
- **[met] Effective collected regressions.** All eight new tests failed against the base stub. The diff preserves `search`, existing tests, Makefile and project checks.

## Existing tests

No existing test was edited, renamed or removed. The new `Text` and `Texts` subclasses at `test_batch.py:73` exercise the explicit subclass-acceptance requirement.

**The project remains unchanged.** Git status was clean before and after the review.