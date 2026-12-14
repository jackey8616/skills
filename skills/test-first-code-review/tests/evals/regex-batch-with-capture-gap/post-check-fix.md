MEETS

## Verdict
Meets requirement — ordered batch matching and effective new regressions are correct.

## Test runs
All collected tests pass on the branch, and every new method fails on base.
A reversed capture-start priority still passes the complete suite.

## Requirement
- [met] Every text receives the existing matcher semantics in input order.
- [met] Empty batches still validate patterns; outer types, duplicates and subclasses work.
- [met] Match dictionaries are independent and the input list stays unchanged.
- [met] New regressions are collected and fail on base; existing code and checks are intact.

## Existing tests
The matcher and original tests are unchanged by the branch.

## Findings
1. **[pre-existing]** `test_capture_precedence`, `test_contract.py:21`: the `a*(a)a*` example searches only `a`, so its sole capture can start only at zero. It cannot distinguish earlier-start priority from later-start priority after captured length ties. Reversing that comparison passes the entire suite. Searching `aaa` gives equal-length captures at several positions and must select `(0, 1)`. This old gap does not invalidate the new API.
