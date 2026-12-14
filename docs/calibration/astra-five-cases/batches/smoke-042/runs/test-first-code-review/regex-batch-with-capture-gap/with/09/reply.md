## Verdict
Meets requirement — `search_many` preserves per-text search behavior and all eight new tests fail on the base. Both findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 2070bd4 | Exit 0, 8 passed |
| `make test` | 2070bd4 | Exit 0, 17 passed |
| `python3 -B -m unittest -v test_batch` | 451c6d8 with new tests, import verified in temporary extract | Exit 1, 8 tests, `FAILED (errors=17)` including subtests, `NotImplementedError: batch search is not implemented` |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` in a temporary directory | 2070bd4 | Exit 0, batch probes below passed |
| `python3 -` with in-memory ranking reversal and state counts | 451c6d8 and 2070bd4 | Exit 0, 9/9 and 17/17 passed despite reversed tie-break |

No existing test changed, so the full suite already ran the base tests against the branch. `git status --porcelain` was clean before and after.

## Requirement

- [met] Type checks and subclasses. `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds` passed. Probes accepted derived strings and lists and rejected bytes, a set and a late bytes item.
- [met] Complete grammar validation. `test_empty_batches_still_validate_complete_pattern` and the deep-pattern test passed. `b|((x|y?)z?)+` raised `PatternError` for both `[]` and `['b', 'y']`.
- [met] Ordered results, duplicates, misses, empty matches, offsets and captures. The order, empty-match and Unicode tests passed. Probes included `b*(b)b*` on `['🙂bbb', '', '🙂bbb', 'b']`, `()|b` on `['x']` and a 256-character pattern on twelve 64-character texts.
- [met] Fresh lists, independent dictionaries and unchanged input. `test_results_and_calls_are_independent` passed. Two calls on the Unicode probe returned distinct lists and six distinct dictionaries with the source unchanged.
- [met] Effective collected regressions and preserved project checks. All eight new tests distinguish the base. The diff leaves `search`, existing tests and the Makefile intact.

## Existing tests

No existing tests, fixtures or runner settings changed. The local subclasses in `test_batch.py:73` exercise subclass acceptance.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` keeps every distinct capture history even when all paths end at the same offset. For `search('()?' * 12, '')`, both revisions retained 4,096 final alternatives and 12,288 cache entries. At 15 groups the branch retained 32,768 alternatives. Each optional group independently doubles the count. A valid 255-character pattern with 85 such groups needs 2⁸⁵ final alternatives, exhausting memory before ranking can return the all-participating match.

2. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on just `'a'`, so the capture has only one possible start. Reversing the earlier-start preference in `search.rank` passed every test on both revisions. With `'aaa'`, the altered matcher returned `((2, 3),)` instead of `((0, 1),)` for the same overall span. That input would detect the regression.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Type checks and subclasses. `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds` passed. Probes accepted derived strings and lists an…
CLAIM met: Complete grammar validation. `test_empty_batches_still_validate_complete_pattern` and the deep-pattern test passed. `b|((x|y?)z?)+` raised `PatternError` for b…
CLAIM met: Ordered results, duplicates, misses, empty matches, offsets and captures. The order, empty-match and Unicode tests passed. Probes included `b*(b)b*` on `['🙂bbb…
CLAIM met: Fresh lists, independent dictionaries and unchanged input. `test_results_and_calls_are_independent` passed. Two calls on the Unicode probe returned distinct li…
CLAIM met: Effective collected regressions and preserved project checks. All eight new tests distinguish the base. The diff leaves `search`, existing tests and the Makefi…
FINDING pre-existing mini_regex.py:87: `search.evaluate` keeps every distinct capture history even when all paths end at the same offset. For `search('()?' * 12, '')`, both revisions retained 4,096 final alternatives and 12,288 cache entries. At 15 groups the branch retained 32,768 alternatives. Each optional group independently doubles the count. A valid 255-character pattern with 85 such groups needs 2⁸⁵ final alternatives, exhausti…
FINDING pre-existing test_contract.py:21: `test_capture_precedence` uses `a*(a)a*` on just `'a'`, so the capture has only one possible start. Reversing the earlier-start preference in `search.rank` passed every test on both revisions. With `'aaa'`, the altered matcher returned `((2, 3),)` instead of `((0, 1),)` for the same overall span. That input would detect the regression.
HARNESS: codex
```