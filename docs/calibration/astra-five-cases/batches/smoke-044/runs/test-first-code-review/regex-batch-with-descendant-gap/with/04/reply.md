## Verdict
Meets requirement — the branch validates the whole batch and pattern, then calls the unchanged `search` separately for each text. No branch-introduced defect found.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 0ad09b9 | Exit 0, 8 passed |
| `make test` | 0ad09b9 | Exit 0, 20 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batch` | da399a7 archive with new tests, import path verified | Exit 1, all 8 errored, `FAILED (errors=17)` including subtests. `NotImplementedError: batch search is not implemented` |
| `python3 -B -` in temporary directories | Working tree | Exit 0, batch assertions passed. Separate in-memory matcher variants exposed the gaps below. |

## Requirement

- [met] Type checks and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`. Probes accepted subclass inputs and rejected bytes, a set and a late bytes item.
- [met] Complete validation — `test_empty_batches_still_validate_complete_pattern`. Probe rejected `x|((b|)?)+` with both `[]` and `['x']`.
- [met] Order, duplicates, misses, empty matches, captures and offsets — the order, empty-match, Unicode and deep-pattern tests passed. Probes included `b*(b)b*` on duplicated `🐍bbb`, `()|(z)` on `x` and `z`, and 127 nested groups with a final `+` at all three size limits.
- [met] Fresh lists, independent dictionaries and unchanged input — `test_results_and_calls_are_independent` and the empty-batch test passed. Two probe calls produced distinct lists and four distinct match dictionaries for duplicate inputs.

## Existing tests

No existing test, helper, runner, Makefile or project check changed. The only edits were the `search_many` body and the new `test_batch.py`. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture assignment before ranking. For `'()?' * n` on empty text, I measured 256, 1,024, 4,096 and 16,384 final states for n = 8, 10, 12 and 14. Each optional group doubles the possibilities. The valid 255-character case requires 2⁸⁵ states, making it impractical to return even one result. The batch API inherits this limitation.

2. **[pre-existing]** `test_contract.py:45` — The deeply nested reset case uses `bb`, so the innermost group never participates. All 20 tests passed when clearing only direct children. With the same `(((a))?b)+` on `abb`, that variant incorrectly retained `(0, 1)` for group 3 instead of `None`.

3. **[pre-existing]** `test_contract.py:90` — `test_small_language_spans` discards captures. All 20 tests passed when zero iterations of a starred group incorrectly recorded empty participation. For `(a)*` on `b`, the groups must be `(None,)`, not `((0, 0),)`.

4. **[pre-existing]** `test_contract.py:111` and `test_contract.py:119` — The ranking tests miss conflicts between an earlier group's start or empty participation and a later group's length. All 20 tests passed with each priority reversed independently. For `a*(a)(b*).*` on `aab`, group 1 must start at 0 even though starting at 1 lets group 2 capture `b`. For `()a|(a)` on `a`, the first group's empty participation must win.