## Verdict

Meets requirement — The branch implements `search_many` and adds eight effective regression tests. Both findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 6e32230 | Exit 0, 8 passed |
| `make test` | 6e32230 | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_batch` | 3185307 with new tests | Exit 1, all 8 errored including subtests. Verified import from the extracted base. |
| Base tests on branch | 6e32230 | All 11 passed in `make test`. No existing test changed. |
| `python3 -B -` in temporary directories | 6e32230 | Exit 0. Batch probes passed. In-memory controls confirmed both findings. |

Base failure excerpt

```text
NotImplementedError: batch search is not implemented
FAILED (errors=17)
```

## Requirement

- [met] Type validation and ordinary subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`. Probes accepted subclass inputs and rejected a bytes pattern, a set and a late boolean.
- [met] Order, duplicates, misses, empty matches, selection, captures and offsets — the first three tests in `test_batch.py`. Probes checked `b*(b|cc).*` on `['🙂bcc', 'z', '🙂bcc', 'b']` and `()|q` on two empty matches.
- [met] Full validation — `test_empty_batches_still_validate_complete_pattern` and the deep-pattern test. Probes rejected `x|((y|z?))+` on both `[]` and `['x']` and accepted a valid 256-character quantified pattern.
- [met] Fresh lists, independent dictionaries and unchanged inputs — `test_results_and_calls_are_independent`. Probes verified six distinct dictionaries across two calls, fresh empty lists and unchanged source contents.
- [met] Effective collected regressions and preserved project checks — all eight new tests failed on base. The diff leaves `search`, existing tests and Makefile intact. Git status was clean before and after.

## Existing tests

No existing test, helper or runner changed. The local subclasses at `test_batch.py:73–76` exercise the subclass requirement.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture combination until ranking. On an empty text, each `()?` doubles the states because an unmatched group and an empty capture differ. I measured 16,384 alternatives and 49,152 cache entries for 14 groups. The valid 255-character pattern `'()?' * 85` would require 2⁸⁵ final alternatives, making this in-bounds search infeasible. The branch inherits this limitation from `search`.

2. **[pre-existing]** `test_contract.py:110` — `test_capture_length_before_start` checks unequal lengths, leaving the earlier-start tie-break for equal lengths unguarded. Reversing that tie-break in `rank` at `mini_regex.py:143` in memory still passed all 19 tests. For `search('a*(a)a*', 'aa')`, the modified matcher captured `(1, 2)` instead of the required `(0, 1)` for the same overall span.