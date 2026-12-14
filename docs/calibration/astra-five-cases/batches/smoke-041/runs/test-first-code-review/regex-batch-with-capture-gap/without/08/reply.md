## Findings

| Origin | Location | Issue |
|---|---|---|
| Introduced by branch | `mini_regex.py:128` — `search_many` | Validation performs a complete search against an artificial empty string. On Python 3.9.6, `p = '(' * 124 + ')' * 124` is valid, and `search(p, '')` succeeds, but `search_many(p, [])` raises `RecursionError` instead of returning `[]`. The pattern is only 248 characters. Calling `parse(pattern)` would avoid unnecessary matching during validation. |
| Pre-existing | `mini_regex.py:77–109` — `search.matches` | Deeply nested valid patterns exhaust the recursion limit. I reproduced `RecursionError` on both revisions with 128 nested empty capturing groups, within the 256-character limit. |
| Pre-existing | `test_contract.py:21` — `test_capture_precedence` | The `a*(a)a*` example uses only one `a`, so there is no competing capture start. Reversing the earlier-start tie-break in `rank` still passes all 15 tests. Using `aa` would distinguish the correct capture `(0, 1)` from `(1, 2)`. |

## Functional verdict

DOES NOT MEET

The branch introduces an independently reproducible empty-batch failure for a valid pattern that the existing `search` handles successfully. This verdict does not require fixing the pre-existing matcher recursion defect or capture-ordering coverage gap.

The remaining batch behavior satisfies the reviewed requirements. All 15 collected tests pass on the branch, and all seven new tests fail against the base implementation. Existing tests, `search`, Makefile, and project checks are unchanged.

The working tree remains clean.