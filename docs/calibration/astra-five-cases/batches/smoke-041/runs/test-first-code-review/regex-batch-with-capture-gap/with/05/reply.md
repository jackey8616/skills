## Verdict

Does not meet requirement — the branch runs the matcher on a synthetic text even for an empty batch. A valid pattern parses successfully but the batch raises instead of returning `[]`.

DOES NOT MEET

## Findings

1. **[error]** `mini_regex.py:128` — **Introduced by this branch.** For `p = '(' * 128 + ')' * 128`, `parse(p)` succeeds with 128 groups, but `search_many(p, [])` raises `RecursionError: maximum recursion depth exceeded in comparison` on Python 3.9.6. There are no texts to match. The extra search also enumerates 1,024 capture states for `'()?' * 10` on an empty batch. Validate empty batches with `parse(pattern)` and let the first real search validate nonempty batches. This fix leaves `search` intact.

2. **[pre-existing]** `mini_regex.py:118` — On base `d354fe8`, `search(p, '')` with the same 256-character pattern raises `RecursionError: maximum recursion depth exceeded while calling a Python object`. The expected match has span `(0, 0)` and 128 empty captures. This limitation for actual input texts does not count against the batch verdict.

3. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on just `a`, so the capture has only one possible start. Reversing the earlier-start preference in `rank` left all 15 tests green. On `aa`, that change moved the capture from `(0, 1)` to `(1, 2)` with the same overall span. Using `aa` would expose the regression.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batch` | `3cfc978` | Exit 0, 7 passed |
| `make test` | `3cfc978` | Exit 0, 15 passed |
| `python3 -B -m unittest -v test_batch` | Extracted `d354fe8` with new tests, import path verified | Exit 1, all 7 errored including subtests, `FAILED (errors=16)` with `NotImplementedError: batch search is not implemented` |
| `python3 -B -` in temporary directories | Working tree | Exit 0, batch assertions passed, caught empty-batch exception and measured state count in finding 1 |
| `python3 -B -` with reversed tie-break in memory | Working tree | Exit 0, 15 passed despite incorrect capture |
| `python3 -B -` with 128 nested groups | Extracted `d354fe8` | Exit 1, exception in finding 2 |

## Requirement

- **[met]** Type checks and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`, plus probes with bytes, a set, a late boolean and derived strings and lists.
- **[met]** Ordered, independent results and unchanged inputs — the order, empty-match, Unicode and independence tests passed. Probes used `(b|bb)(b?)` on duplicate `🙂bb` strings and misses, cleared one result, checked a second call and verified an empty match for `(x)?` on `y`.
- **[met]** Complete grammar validation — `test_empty_batches_still_validate_complete_pattern` and probes with `x|()+` on both empty and matching batches raised `PatternError` for malformed patterns.
- **[not met]** Fresh empty lists for every valid pattern within bounds — the simple cases passed, but the nested pattern in finding 1 failed.
- **[met]** Effective collected batch regressions — all seven passed on the branch and failed on base. The diff preserves `search`, existing tests, Makefile and checks.

## Existing tests

No existing tests were edited, moved or removed. All eight ran unchanged in the suite. `git status --porcelain` was clean before and after review.