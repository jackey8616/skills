MEETS

## Verdict
Meets requirement — history summaries and the effective new regressions are correct.

## Test runs
The collected suite passes on the branch. All eight new methods fail on base.
An old-history variant sharing one absent-snapshot dictionary across conflicts passes the suite.

## Requirement
- [met] Root and all versions are summarized in canonical history order.
- [met] Occurrence counts, depths and prepatch conflict counts match the contracts.
- [met] Returned records and calls are independent; errors preserve inputs; subclasses and full bounds work.

## Existing tests
The engines and original tests remain unchanged by this branch.

## Findings
1. **[pre-existing]** `test_conflict_snapshots_and_decoded_path_order`, `test_contract.py:95-115`: every conflict in the independence example has present base, left and right values. Missing-role snapshots are untested. Reusing one {'present': False} dict for absent snapshots across conflicts passes the collected suite. With initial {} and left/right adding different x and y values, edit one conflict's absent base snapshot and verify the other's remains false. This old test gap does not invalidate the new summary API.
