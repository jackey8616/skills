## Verdict

Meets requirement — all eight new tests pass on the branch and fail on the base. Both findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 235b31b | Exit 0, 8 passed |
| `make test` | 235b31b | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest test_batch` | 9f0c87a with new tests | Exit 1, all 8 errored including subtests. Verified import from `review.2RNOPe/mini_regex.py` |
| `python3 -B -` in temporary directories | 235b31b | Exit 0, batch probes passed. Profiled state counts and ran all 20 tests against an in-memory capture reset mutation |
| `python3 -B -` with base source loaded in memory | 9f0c87a | Exit 0, confirmed errors in all 8 distinct test methods |

Base failure excerpt

```
NotImplementedError: batch search is not implemented
FAILED (errors=17)
```

## Requirement

- [met] Type and grammar validation. The type, subclass and empty-batch tests passed. Probes accepted subclasses and rejected bytes, a set, a late boolean and `c|((x|))+` with both `[]` and `['c']`.
- [met] Ordered per-text matches, captures and offsets. The order, empty-match, Unicode and depth tests passed. Probes checked `(c|cc)()` on duplicate emoji-prefixed strings, misses, `()?` and a 256-character pattern across twelve 64-character texts.
- [met] Fresh lists, independent dictionaries and unchanged inputs. The independence test passed. Clearing one probe result left its duplicate, the second call and the input intact.
- [met] Effective collected regressions and preservation of existing behavior. All eight new methods failed on the base. The diff leaves `search`, existing tests, Makefile and project checks intact.

## Existing tests

No existing test was edited, renamed or removed. The new `Text` and `Texts` classes at `test_batch.py:73` exercise subclass acceptance. Git status was clean before and after the review.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every combination of optional captures until ranking. On empty text, `'()?' * n` produced 256, 4,096 and 32,768 final states for 8, 12 and 15 groups. At 85 groups, a valid 255-character pattern, that requires 2⁸⁵ states for one empty match. This can exhaust memory well within the contract bounds.

2. **[pre-existing]** `test_contract.py:45` — In `test_last_iteration_resets_nested_groups`, `(((a))?b)+` on `bb` never sets the innermost capture. All 20 tests passed when I changed the matcher in memory to clear only immediate children on group entry. Using `abb` exposes the stale grandchild. The mutation returned `((2, 3), None, (0, 1))` where the unchanged matcher correctly returned `((2, 3), None, None)`.

Neither finding was introduced by this branch or changes the functional verdict for `search_many`. The project remains unchanged.