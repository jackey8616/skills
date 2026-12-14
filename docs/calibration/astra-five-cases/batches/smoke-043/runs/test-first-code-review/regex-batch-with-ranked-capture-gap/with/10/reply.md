## Verdict
Meets requirement — `search_many` passed the batch checks. Both findings predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | c6d27a4 | Exit 0, 8 passed |
| `make test` | c6d27a4 | Exit 0, 19 passed, including all 11 unchanged tests |
| `python3 -B -m unittest -v test_batch` | e167898, verified temporary import | Exit 1, all 8 errored, including 17 errors across tests and subtests. `NotImplementedError: batch search is not implemented` |
| `python3 -B -` in a temporary directory | c6d27a4 | Exit 0, batch probes passed. Reversing the capture-start preference in memory still left 19 passing tests. |
| `python3 -B -` with `sys.setprofile` | c6d27a4 | Exit 0, counted 64, 512 and 4,096 alternatives for 6, 9 and 12 optional empty groups |

## Requirement

- [met] Type and grammar validation — the batch validation tests and probes rejected bytes, a set, a late bytes item and `b|((x|)y?)+` with both an empty batch and a matching first text. Ordinary subclasses passed.
- [met] Ordered results and capture semantics — the order, Unicode, reset and empty-match tests passed. Probes with `b*(b)b*` on `['😺bb', '', '😺bb', 'b']` and `()?` on `['z']` confirmed offsets, ties, duplicates, misses and empty captures.
- [met] Fresh results and unchanged inputs — the independence test and duplicate probe verified distinct lists and dictionaries across calls. Clearing one result left the others and input intact.
- [met] Bounds and regression checks — deep nesting and full-size tests passed, as did a separate 256-character pattern on twelve 64-character texts. All new tests detected the base stub.

## Existing tests

No existing tests, `search`, Makefile or project checks changed. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every capture combination until ranking. Each `()?` on empty text doubles the states because an unmatched group and an empty capture are distinct. The measured counts above imply that `search('()?' * 85, '')`, a valid 255-character pattern, would require 2⁸⁵ final states. This exhausts practical memory even for one empty text.

2. **[pre-existing]** `test_contract.py:110` — `test_capture_length_before_start` checks unequal lengths. No collected test detects a reversed start preference when lengths tie. With that reversal, `search('a*(a)a*', 'aa')` returned `groups=((1, 2),)` instead of `((0, 1),)` while the whole suite passed.