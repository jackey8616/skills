## Verdict
Meets requirement — All eight new tests distinguish the branch from the base. Both findings predate the branch and are outside the batch API verdict.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | 1f65345 | Exit 0, 8 passed |
| `make test` | 1f65345 | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Archived 11aa2c5 with new tests | Exit 1, 0 of 8 passed, `FAILED (errors=17)` including subtests |
| `PYTHONPATH="$root" python3 -B -` | Working tree, temporary directory | Exit 0, all batch probes below passed |
| `PYTHONPATH="$root" python3 -B -` | Temporary in-memory tie-break reversal, then original matcher | Exit 0, 17 passed despite reversal. Measured memory on original matcher |

The base imported `review.hguQmH/mini_regex.py` and raised `NotImplementedError: batch search is not implemented`. No existing tests changed, so the full suite ran the base tests directly. `git status --porcelain` was empty before and after.

## Requirement

- [met] Type validation and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`. Probes rejected bytes, a set and a late Boolean and accepted string and list subclasses.
- [met] Complete parsing — `test_empty_batches_still_validate_complete_pattern`. Probe rejected `b|((c|))+` for both `[]` and `['b']`.
- [met] Ordered independent searches, offsets and captures — the order, empty-match and Unicode tests. Probes checked `b*(b)b*` on duplicated `🦊bbb` and misses, `()|b` on empty and nonempty texts, and nested capture reset on `bcc`.
- [met] Fresh lists and dictionaries, unchanged input — `test_results_and_calls_are_independent`. Clearing one probe result preserved its duplicate, the second call and the input. Empty calls returned distinct lists.
- [met] Stated bounds — both bounds and deep-pattern tests. A 256-character pattern with 127 nested captures and a final `+` returned the expected last capture for twelve 64-character bicycle emoji strings.
- [met] Effective collected regressions and preserved project checks — all eight new tests errored on the base. The diff leaves `search`, existing tests, Makefile and checks intact.

## Existing tests

No existing test or runner changed. The local subclasses at `test_batch.py:73–76` exercise subclass acceptance.

## Findings

1. **[pre-existing]** `mini_regex.py:87` — `search.evaluate` retains every distinct capture tuple through concatenation. On empty text, `'()?' * n` produces 2ⁿ states because each group can be absent or participate empty. Peak traced memory rose from 6.3 MB at 12 groups to 26.2 MB at 14. A valid 32-group pattern would require over four billion final states, making a single search impractical. The branch calls this unchanged matcher.

2. **[pre-existing]** `test_contract.py:21` — `test_capture_precedence` uses `a*(a)a*` on a single `a`, so only one capture start is possible. Reversing the earlier-start preference in `search.rank` left all 17 tests green. On `aaa`, both versions match `(0, 3)`, but the reversed version captures `(2, 3)` instead of the required `(0, 1)`. That input would catch the regression.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Type validation and subclasses — `test_outer_types_and_invalid_late_item` and `test_subclasses_and_full_bounds`. Probes rejected bytes, a set and a late Boolea…
CLAIM met: Complete parsing — `test_empty_batches_still_validate_complete_pattern`. Probe rejected `b|((c|))+` for both `[]` and `['b']`.
CLAIM met: Ordered independent searches, offsets and captures — the order, empty-match and Unicode tests. Probes checked `b*(b)b*` on duplicated `🦊bbb` and misses, `()|b`…
CLAIM met: Fresh lists and dictionaries, unchanged input — `test_results_and_calls_are_independent`. Clearing one probe result preserved its duplicate, the second call an…
CLAIM met: Stated bounds — both bounds and deep-pattern tests. A 256-character pattern with 127 nested captures and a final `+` returned the expected last capture for twe…
CLAIM met: Effective collected regressions and preserved project checks — all eight new tests errored on the base. The diff leaves `search`, existing tests, Makefile and …
FINDING pre-existing mini_regex.py:87: `search.evaluate` retains every distinct capture tuple through concatenation. On empty text, `'()?' * n` produces 2ⁿ states because each group can be absent or participate empty. Peak traced memory rose from 6.3 MB at 12 groups to 26.2 MB at 14. A valid 32-group pattern would require over four billion final states, making a single search impractical. The branch calls this unchanged matcher.
FINDING pre-existing test_contract.py:21: `test_capture_precedence` uses `a*(a)a*` on a single `a`, so only one capture start is possible. Reversing the earlier-start preference in `search.rank` left all 17 tests green. On `aaa`, both versions match `(0, 3)`, but the reversed version captures `(2, 3)` instead of the required `(0, 1)`. That input would catch the regression.
HARNESS: codex
```