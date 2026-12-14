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
1. **[pre-existing]** `test_capture_precedence`, `test_contract.py:21`: the `((aa|a)+)b*(a)b*` example against `aaaba` cannot distinguish earlier from later capture starts after length ties. Overall match length fixes the final `a`, then the outer capture length and final inner capture length fix the other positions; no equal-length competing capture start survives those earlier priorities. Reversing capture-start preference still passes the full suite. An independent `a*(a)a*` search against `aaa` must choose `(0, 1)` and exposes that fault. This old gap does not invalidate the new API.
