## Findings

- **Introduced by this branch — `search_many`, `mini_regex.py:128`.** Empty batches execute a full match instead of just validating the pattern. With `p = '(' * 124 + ')' * 124`, `search(p, '')` succeeds, but `search_many(p, [])` raises `RecursionError` on the project's Python 3.9.6 runtime. The expected result is `[]`. This valid 248-character pattern is within bounds.
- **Pre-existing — `search.matches`, `mini_regex.py:77–109`.** Deeply nested valid patterns can exhaust Python's recursion limit. I reproduced this on both revisions with `search('(' * 128 + ')' * 128, '')`. The contract requires an empty match with 128 participating captures.
- **Pre-existing — `Contract.test_capture_precedence`, `test_contract.py:21`.** The `a*(a)a*` example uses a single `a`, so there is only one possible capture position. It cannot detect incorrect earlier-start tie-breaking. I reversed that tie-breaker in memory and all 15 collected tests still passed. Using `aa` would distinguish the required `(0, 1)` capture from `(1, 2)`.

## Functional verdict

DOES NOT MEET

The verdict rests on the branch-specific empty-batch failure. The pre-existing matcher defect and coverage gap are independent findings.

## Verification

- All 15 collected tests pass with `make test`.
- All seven new batch tests fail against the base implementation.
- Existing tests, `search`, Makefile and project checks are unchanged.
- The working tree remains clean.