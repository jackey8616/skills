## Verdict
Meets requirement — `search_many` passed the batch checks. The findings below predate the branch and do not affect this verdict.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batch` | `4ae9a91` | Exit 0, 8 passed |
| `make test` | `4ae9a91` | Exit 0, 19 passed, including all 11 unchanged tests |
| `python3 -B -m unittest -v test_batch` | Archived `774a965` with new tests | Exit 1, all 8 errored, including subtests. Verified the import came from the archive. |
| `python3 -B -` batch probes | Working tree, temporary directory | Exit 0, all assertions passed |
| `python3 -B -` ranking mutations and state counts | Working tree, temporary directory | Exit 0, both faulty rankings below passed all 19 tests |

Base failure excerpt

```text
NotImplementedError: batch search is not implemented
FAILED (errors=17)
```

## Requirement

- [met] Type validation and subclass support. The type and subclass tests passed. Probes accepted list and string subclasses and rejected a bytes pattern, a set and a late bytes item.
- [met] Complete validation. The empty-batch test passed. `b|((c|))+` raised `PatternError` for both `[]` and `['b']`.
- [met] Ordered, independent results without input mutation. The order and independence tests passed. Two calls with `b*(b)b*` on `['🙂bbb', 'c', '🙂bbb', '']` preserved the input and returned distinct lists and four distinct match dictionaries.
- [met] Selection, captures, offsets and empty matches. The regex, empty-match and depth tests passed. Probes confirmed the earliest tied capture after an emoji, both outcomes of `()|x`, and 127 nested captures under `+` at the 256-character pattern, 64-character text and 12-text limits.

## Existing tests

No existing test, helper, runner, project check or `search` code changed. The new `Text` and `Texts` subclasses at `test_batch.py:73–76` exercise subclass acceptance. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `mini_regex.py:83` — `search.evaluate` retains every distinct capture tuple until ranking. On empty text, repeating `()?` 8, 12 and 15 times produced 256, 4,096 and 32,768 final states. Each optional group independently adds an unmatched or empty capture. A valid 255-character pattern with 85 such groups therefore requires 2⁸⁵ states, making this in-bounds search impractical.
2. **[pre-existing]** `test_contract.py:9` — `test_capture_precedence` and `test_capture_length_before_start` leave the earlier-start tie-break unguarded. Reversing it passed all 19 tests but made `b*(b)b*` on `bbb` capture `(2, 3)` instead of `(0, 1)`. Deferring that tie-break until after later groups also passed all 19 but made `.*(.)(b?).*` on `aab` choose `((1, 2), (2, 3))` instead of `((0, 1), (1, 1))`.