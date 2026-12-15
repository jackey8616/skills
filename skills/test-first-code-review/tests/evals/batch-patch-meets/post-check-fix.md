MEETS

## Verdict
Meets requirement — the batch API and effective new regressions are correct.

## Test runs
The collected suite passes on the branch. Every new batch test fails on the base.
A leading-zero-accepting index parser fails test_contract.py on add, replace and test.

## Requirement
- [met] Batches apply in order to independent results; empty and root-changing batches work.
- [met] Invalid shapes and failed assertions raise PatchError without mutating inputs.
- [met] Shared occurrences and deep values remain independent.
- [met] Effective new regressions are collected; existing tests and runner are unchanged.

## Existing tests
The existing JSON engine and its collected tests are unchanged by this branch.

## Findings
None.
