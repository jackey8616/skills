## Findings

| Origin | Affected code or test | Finding |
|---|---|---|
| Introduced | `mini_regex.py:128`, `search_many` | Empty batches unnecessarily execute the matcher. For `p = '(' * 128 + ')' * 128`, `parse(p)` succeeds, but `search_many(p, [])` raises `RecursionError` instead of returning `[]`. Calling `parse(pattern)` for validation would avoid this failure independently of fixing `search`. |
| Pre-existing | `mini_regex.py:77–99`, `search.matches` | A valid 256-character pattern containing 128 nested empty groups raises `RecursionError` on an empty text. The contract requires an empty match with 128 participating captures. Reproduced on `main`. |
| Pre-existing | `test_contract.py:21`, `Contract.test_capture_precedence` | The earlier-capture-start tiebreaker is ineffective. `a*(a)a*` against `'a'` permits only one capture position. Reversing the implementation’s start-position preference still passes all 15 tests. Using `'aa'` with expected capture `(0, 1)` would detect the regression. |

## Functional verdict

DOES NOT MEET

The branch-specific empty-batch failure determines this verdict. The pre-existing matcher defect and coverage gap are independently reported and do not require fixing to satisfy the batch requirement.

The remaining batch behavior reviewed conforms to the requirement, including input validation, subclasses, ordering, duplicate results, captures, independent dictionaries and input preservation.

## Verification

- All 15 collected tests passed on the branch.
- All seven new batch tests failed against the base implementation.
- Existing tests, `Makefile` and project checks remain intact.
- The working tree remains clean.