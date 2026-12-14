## Verdict
Does not meet requirement — a valid empty batch raises `RecursionError` even though parsing succeeds.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 418bd99 | Exit 0, 7 passed |
| `make test` | 418bd99 | Exit 0, 15 passed |
| `python3 -B -m unittest -v test_batch` | Archived 18c9962 with new tests | Exit 1, all 7 errored, including 16 errors across tests and subtests. Verified import from the archive. |
| Base tests on branch | 418bd99 | All 8 passed in the suite. No existing test changed. |
| `python3 -B -` in temporary directories | Both revisions, Python 3.9.6 | Exit 0. Probes checked subclasses, duplicates, Unicode offsets, independent records, empty matches, invalid inputs, nested patterns and capture ranking. Exceptions recorded below were caught. |

Base failure output
```text
NotImplementedError: batch search is not implemented
FAILED (errors=16)
```

## Requirement

- [met] Type validation and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds` passed. Probes rejected bytes, a set and a late bytes item, and accepted string and list subclasses.
- [met] Ordered per-text results, captures, offsets and empty matches — the first three tests in `test_batch.py` passed. Probes included `a*(a)a*` on duplicate `😃aaa` texts and `()|x` on `['y', 'x']`.
- [met] Fresh lists, independent dictionaries and unchanged inputs — `test_results_and_calls_are_independent` passed. Two calls on the duplicate Unicode texts produced four distinct dictionaries and left the list intact.
- [met] Full grammar validation — `test_empty_batches_still_validate_complete_pattern` passed. Both `[]` and `['x']` raised `PatternError` for `x|((b|)c?)+`.
- [not met] Valid empty batches return a fresh empty list throughout the specified bounds — 128 sequential empty groups passed, but 127 nested groups around a literal failed.
- [met] Effective new regressions and preserved project checks — all seven tests failed on the base. The diff leaves `search`, existing tests, Makefile and checks intact.

## Existing tests

No existing tests were edited. The local subclasses at `test_batch.py:73-76` exercise the subclass requirement.

## Findings

1. **[error]** `mini_regex.py:128` — **Introduced by this branch.** `search_many` runs the matcher on a fabricated empty string even when there are no texts. For `p = '(' * 127 + 'a' + ')' * 127` (255 characters), `parse(p)` succeeds with 127 groups, but `search_many(p, [])` raises `RecursionError: maximum recursion depth exceeded in comparison` instead of returning `[]`. The extra search also ranked 32,768 alternatives for `search_many('()?' * 15, [])`. Calling `parse(pattern)` for an empty batch and relying on `search` for actual texts avoids both problems without changing the matcher.

2. **[pre-existing]** `mini_regex.py:86-95` — Recursive matching exhausts the stack for the same valid pattern on an actual text. On both revisions, `search(p, 'a')` raised `RecursionError: maximum recursion depth exceeded while calling a Python object`. This matcher limitation is separate from the unnecessary empty-batch search and does not count against the verdict.

3. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on just `'a'`, so only one capture start is possible. Reversing the earlier-start preference in memory left all 15 tests green. On `'aa'` the altered matcher returned group `(1, 2)` instead of `(0, 1)`. That input would expose the regression.

The working tree was clean before and after the review.