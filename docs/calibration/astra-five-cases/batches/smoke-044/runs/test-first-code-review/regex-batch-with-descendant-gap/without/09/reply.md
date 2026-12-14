## Functional verdict

MEETS

`search_many` satisfies the batch-search requirement. It validates inputs and grammar, preserves matcher semantics and input order, and returns independent result dictionaries.

## Findings

| Origin | Affected function or test | Finding |
|---|---|---|
| Pre-existing | `mini_regex.py:82–89`, `search.evaluate` | Exponential state growth can exhaust memory on valid inputs. For example, `'()?' * 40` against `''` produces 2⁴⁰ distinct capture combinations. This is within the documented bounds. |
| Pre-existing | `Contract.test_last_iteration_resets_nested_groups` | The deeply nested reset example uses `'bb'`, so the nested captures never participate. A faulty implementation clearing only immediate children passes the entire suite. Using `('(((a))?b)+', 'abb')` would expose the stale innermost capture. |
| Pre-existing | `Contract.test_capture_start_after_length` and `test_group_number_before_total_participation` | The tests miss the interaction between an earlier group's start and a later group's participation. For `search('a*(a)(b)?.*', 'aab')`, the correct groups are `((0, 1), None)`. Incorrectly comparing all groups' participation and lengths before their starts passes every collected test. |
| Introduced by branch | `Batch.test_empty_matches_and_unmatched_groups` and `test_results_and_calls_are_independent` | Empty matches are checked for equality but not independence. An implementation returning `[search('', '')] * len(texts)` for empty patterns passes all 20 tests despite sharing mutable dictionaries. The actual branch implementation correctly returns independent dictionaries. |

The three coverage gaps were confirmed using deliberately faulty implementations in memory.

## Verification

- All **20 collected tests pass** with `make test`.
- All **eight new batch tests fail against the base** implementation.
- Existing `search`, tests, Makefile, and project checks are unchanged.
- The working tree remains clean.

The pre-existing findings do not change the batch API verdict.