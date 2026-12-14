## Functional verdict

DOES NOT MEET

The branch introduces a failure for valid empty batches by executing a match solely to validate the pattern.

## Findings

| Origin | Location | Issue |
|---|---|---|
| **Introduced** | `mini_regex.py:128` — `search_many` | `search(pattern, '')` performs unnecessary matching. With `p = '(' * 128 + ')' * 128`, `search_many(p, [])` raises `RecursionError` instead of returning `[]`, although `parse(p)` succeeds. The pattern is exactly 256 characters and valid. Validation alone would avoid this failure. |
| **Introduced** | `mini_regex.py:128` — `search_many` | The same unnecessary match causes exponential work even for empty batches. For example, `'()?' * 85` is a valid 255-character pattern with \(2^{85}\) distinct capture combinations on empty text. An empty batch requires only pattern validation. |
| **Pre-existing** | `mini_regex.py:76–109` — `search.matches` | Deeply nested valid patterns exhaust Python's recursion limit. I reproduced `RecursionError` on the base with `search('(' * 128 + ')' * 128, '')`. The expected result is an empty match with 128 participating empty captures. |
| **Pre-existing** | `mini_regex.py:84–109` — `search.matches` | Exhaustively materializing capture combinations causes exponential resource consumption for valid inputs such as `'()?' * 85` against `''`. |
| **Pre-existing** | `test_contract.py:21` — `test_capture_precedence` | The `a*(a)a*` case uses `'a'`, so only one capture position is possible. It cannot detect an incorrect earlier-start tie-breaker. Using `'aa'` with expected capture `((0, 1),)` would distinguish the alternatives. I reversed that tie-breaker in a temporary copy and all 15 tests still passed. |

## Verification

- All 15 collected tests pass on the branch.
- All seven new batch test methods fail against the base implementation.
- Existing tests, `search`, the Makefile and project checks are unchanged.
- The working tree remains clean.

The new tests otherwise provide effective coverage of ordering, duplicates, validation, subclasses, capture behavior, offsets and result independence.

The verdict is based on the branch-specific empty-batch failure. The pre-existing matcher defects and regression-test gap are independent findings and are not conditions for accepting the new API.