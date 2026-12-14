## Verdict

Meets requirement — The branch implements the batch API and all eight new tests fail on the base. The findings below predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | b81ece3 | Exit 0, 8 passed |
| `make test` | b81ece3 | Exit 0, 19 passed, including all 11 unchanged tests |
| `python3 -B -m unittest -v test_batch` | 76c7353 archive with new tests | Exit 1, all 8 errored, 17 errors including subtests |
| `python3 -B -` with batch assertions in a temporary directory | b81ece3 | Exit 0, all probes passed |
| `python3 -B -` with profiling and in-memory changes to ranking and capture clearing | b81ece3 | Exit 0, results below |

The base traceback confirmed the temporary archive’s `mini_regex.py:156` raised `NotImplementedError: batch search is not implemented`.

## Requirement

- [met] Type validation and subclasses. The type and bounds tests passed. Probes accepted string and list subclasses together and rejected bytes, a set and a late bytes item.
- [met] Complete validation. The empty-batch and deep-pattern tests passed. `x|((b|))+` raised `PatternError` for both `[]` and `['x']`. A valid 256-character pattern passed with 12 texts of 64 characters each.
- [met] Ordered, independent results and unchanged inputs. The order, empty-match, Unicode and independence tests passed. Two calls with `x*(x)x*` on `['🦊xx', '', 'x', '🦊xx']` preserved the input, returned six distinct dictionaries across two lists and selected capture `(1, 2)` for both duplicates. `()|x` also preserved empty matches and unmatched groups.
- [met] Effective collected regressions and preserved project checks. The base run and diff confirm this. Only `search_many` and the new test file changed.

## Existing tests

No existing test, helper or runner changed. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture combination until ranking. For `'()?' * n` on empty text, I measured 1,024 candidates at 10 groups and 16,384 at 14. The valid 255-character case has 2⁸⁵ candidates, making completion impractical even for one empty text. This is a resource limit in the original matcher.

2. **[pre-existing]** `test_contract.py:110` — `test_capture_length_before_start` compares different lengths. No collected test caught reversing the earlier-start rule for equal lengths. All 19 passed even though `a*(a)a*` on `aa` then captured `(1, 2)` instead of `(0, 1)`. They also passed when a later group’s length took priority over the first group’s start, changing `a*(a)(b?).*` on `aab` from `((0, 1), (1, 1))` to `((1, 2), (2, 3))`.

3. **[pre-existing]** `test_contract.py:42` — `test_last_iteration_resets_nested_groups` misses stale captures beyond the first nested slot. Restricting clearing to the entering group and the next slot passed all 19 tests. For `(((a))?b)+` on `abb`, that change left group 3 at `(0, 1)` when both nested groups should be `None`.