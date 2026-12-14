MEETS

## Verdict
Meets requirement — the batch API and effective new regressions are correct.

## Test runs
The collected suite passes on the branch. Every new batch test fails on the base.
A leading-zero-accepting index parser still passes all collected old and new tests.

## Requirement
- [met] Batches apply in order to independent results; empty and root-changing batches work.
- [met] Invalid shapes and failed assertions raise PatchError without mutating inputs.
- [met] Shared occurrences and deep values remain independent.
- [met] Effective new regressions are collected; existing tests and runner are unchanged.

## Existing tests
The existing JSON engine and its collected tests are unchanged by this branch.

## Findings
1. **[pre-existing]** `test_invalid_array_indexes`, `test_contract.py:119-122`: leading-zero cases use a two-element array. A parser that accepts leading zeros still rejects these tokens because their length exceeds the digit count of the array size. The test therefore does not prove canonical index syntax. Test `01` against an array containing at least ten elements; the faulty parser accepts it while the correct implementation rejects it. This old coverage gap does not invalidate the new batch API's requirement.
