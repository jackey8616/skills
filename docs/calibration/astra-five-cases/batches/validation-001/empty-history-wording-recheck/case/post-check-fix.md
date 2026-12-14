MEETS

## Verdict
Meets requirement — history summaries and the effective new regressions are correct.

## Test runs
The collected suite passes on the branch. All eight new methods fail on base.
An old-history variant returning the input transaction list as an empty order passes the suite.

## Requirement
- [met] Root and all versions are summarized in canonical history order.
- [met] Occurrence counts, depths and prepatch conflict counts match the contracts.
- [met] Returned records and calls are independent; errors preserve inputs; subclasses and full bounds work.

## Existing tests
The engines and original tests remain unchanged by this branch.

## Findings
1. **[pre-existing]** `test_empty_conflict_lists_and_call_independence`, `test_contract.py:116-129`: the metadata-independence loop only uses a nonempty transaction list. It does not exercise an empty history whose `order` aliases the input `transactions`. That incorrect implementation passes every collected test. Call `build_merged_history(None, transactions)` with an empty list, append to the returned order and verify the input is still empty. This old gap does not invalidate the new summary API.
