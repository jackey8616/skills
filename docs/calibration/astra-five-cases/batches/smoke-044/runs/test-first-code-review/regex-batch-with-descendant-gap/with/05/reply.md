## Verdict

Meets requirement — the batch API passes the requested checks. Both findings predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 25cf48c | Exit 0, 8 passed |
| `make test` | 25cf48c | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batch` | ad4b585 archive with new tests | Exit 1, 8 tests, `FAILED (errors=17)` including subtests. The imported archive stub raised `NotImplementedError: batch search is not implemented` |
| `python3 -B -` with batch assertions in a temporary directory | 25cf48c | Exit 0, all probes passed |
| `python3 -B -` with in-memory capture clearing limited to two slots | 25cf48c | Exit 0, all 20 tests passed despite a stale capture on `abb` |
| `python3 -B -` with `sys.setprofile` counting rank calls | ad4b585 | Exit 0, 256, 1,024 and 4,096 calls for 8, 10 and 12 optional empty groups |

No existing test file changed, so the full suite ran the original tests directly. `git status --porcelain` was empty before and after testing.

## Requirement

- **[met]** Type validation and subclasses. The type and bounds tests passed, as did probes with subclass inputs, bytes, a set and a late bytes entry.
- **[met]** Complete grammar validation. The empty-batch tests passed. `x|(|y)+` raised `PatternError` for both `[]` and `['x']`.
- **[met]** Ordered per-text results, duplicates, offsets, captures, misses and empty matches. The batch examples passed. Probes checked `b*(b)b*` on `['🙂bbb', '', '🙂bbb', 'b']`, `(|x)` on `y` and a 256-character pattern across twelve 64-character texts.
- **[met]** Fresh lists and dictionaries with unchanged input. The independence test passed. Two calls on the Unicode batch returned distinct lists and six distinct match dictionaries.
- **[met]** Effective collected tests and preserved project checks. All eight new tests failed on the base. The diff only replaces the stub and adds `test_batch.py`, leaving `search`, the Makefile and checks intact.

## Existing tests

No existing tests or helpers changed.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — **Exponential memory consumption for valid patterns.** `search.evaluate` materializes every distinct capture history before ranking. On empty text, each `()?` doubles the states because an unmatched group and an empty capture differ. The base profile confirmed exact doubling per group. The valid 192-character pattern `'()?' * 64` therefore requires 2⁶⁴ final states, exhausting practical memory before returning the all-participating match. This is inherited from `search`.

2. **[pre-existing]** `test_contract.py:45` — **Ineffective regression case for deeply nested capture resets.** `test_last_iteration_resets_nested_groups` uses `(((a))?b)+` on `bb`. The innermost group never participates, so this case cannot detect a stale grandchild. Clearing only the parent and the next capture slot in memory left all 20 tests green. On `abb` that mutation returned `{'span': (0, 3), 'groups': ((2, 3), None, (0, 1))}`. The correct groups are `((2, 3), None, None)`. Adding that input would exercise the missing reset.

No branch-introduced bugs or ineffective new regression tests were found. The project remains unchanged.