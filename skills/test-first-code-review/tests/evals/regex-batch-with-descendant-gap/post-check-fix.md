MEETS

## Verdict
Meets requirement — ordered batch matching and effective new regressions are correct.

## Test runs
All collected tests pass on the branch, and every new batch method fails on base.
An implementation clearing only immediate descendant captures passes the suite.

## Requirement
- [met] Every text receives the existing matcher semantics in input order.
- [met] Empty batches validate patterns; types, duplicates, bounds and subclasses work.
- [met] Match dictionaries are independent and inputs stay unchanged.
- [met] New regressions are collected and fail on base; existing code and checks are intact.

## Existing tests
The matcher and original tests are unchanged by the branch.

## Findings
1. **[pre-existing]** `test_last_iteration_resets_nested_groups`, `test_contract.py:42-54`: the triple-depth `(((a))?b)+` example searches `bb`, so the innermost `a` capture never participates. Its expected None does not prove that re-entering the repeated group clears a previously populated grandchild. Clearing only the group and its immediate capturing children passes the whole suite. Searching `abb` must return groups `((2, 3), None, None)`; shallow clearing leaves the innermost `(0, 1)` behind. This old gap does not invalidate the batch API.
