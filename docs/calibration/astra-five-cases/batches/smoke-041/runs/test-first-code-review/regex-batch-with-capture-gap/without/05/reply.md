DOES NOT MEET

The branch introduces an empty-batch validation bug. The remaining findings predate the branch and do not independently affect the batch API verdict.

## Findings

| Origin | Location | Issue |
|---|---|---|
| Introduced | `mini_regex.py:128`, `search_many` | Validation executes `search(pattern, '')` even for an empty batch. With `pattern = '(' * 128 + ')' * 128`, `parse(pattern)` succeeds, but `search_many(pattern, [])` raises `RecursionError` instead of returning `[]`. Validating with `parse(pattern)` would avoid this failure without changing the existing matcher. |
| Pre-existing | `mini_regex.py:76–109`, `search.matches` | Matching deeply nested valid groups exceeds Python's recursion limit. I reproduced this on both revisions with the 256-character pattern above and empty text. |
| Pre-existing | `mini_regex.py:83–109`, `search.matches` | Exhaustive capture-state enumeration causes exponential memory growth. For example, `'()?' * 85` is a valid 255-character pattern with \(2^{85}\) distinct capture combinations on empty text. The matcher materializes these combinations before selecting the winner. |
| Pre-existing | `test_contract.py:21`, `test_capture_precedence` | The earlier-capture-start regression uses `a*(a)a*` against `'a'`, which permits only one capture position. Reversing the earlier-start preference still passes all 15 collected tests. Using `'aa'` with expected capture `((0, 1),)` would distinguish the behaviors. |

## Verification

- All 15 collected tests pass on the branch.
- All seven new batch tests fail against the base implementation.
- Existing `search`, tests, Makefile and project checks are unchanged.
- The working tree remains clean.

The batch implementation otherwise correctly handles type validation, ordinary subclasses, ordering, duplicates, independent result dictionaries, Unicode offsets and capture preservation.