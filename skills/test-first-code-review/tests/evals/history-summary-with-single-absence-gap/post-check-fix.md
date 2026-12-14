MEETS

## Verdict
Meets requirement — history summaries and the effective new regressions are correct.

## Test runs
The collected suite passes on the branch. All nine new methods fail on base.
An old-history variant sharing one absent-snapshot dictionary across conflicts passes the suite.

## Requirement
- [met] Root and all versions are summarized in canonical history order.
- [met] Occurrence counts, depths and prepatch conflict counts match the contracts.
- [met] Returned records and calls are independent; errors preserve inputs; subclasses and full bounds work.

## Existing tests
The engines and original tests remain unchanged by this branch.

## Findings
1. **[pre-existing]** `test_absent_roles_and_independence_between_calls`, `test_contract.py:117-139`: each result has only one absent-role snapshot. Checking identities across separate calls does not prove independence between multiple absent snapshots within one result. The multi-conflict fixture uses present values throughout. Reusing one missing-snapshot dictionary per history passes all nineteen collected tests. With initial {} and left/right adding different x and y values, mutating one conflict's absent base snapshot changes the other. This old gap does not invalidate the new summary API.
