MEETS

## Verdict
Meets requirement — allocation reporting and effective new regressions are correct.

## Test runs
The suite passes on the branch; each new report test fails on the base.
Optimizing absolute rather than signed costs still passes all old and new tests.

## Requirement
- [met] Report counts, exact totals, sorted utilization and canonical plan are correct.
- [met] Empty and zero-capacity cases, validation and fresh outputs are covered.
- [met] New tests are collected and fail on the base; old tests and checks are intact.

## Existing tests
The solver and its original suite remain unchanged by this branch.

## Findings
1. **[pre-existing]** `test_exact_large_and_negative_costs`, `test_contract.py:85-91`: its negative-cost assignments are forced by available pairs. Reporting a negative total proves summation, but not that negative costs affect optimization. Minimizing absolute costs passes the suite yet chooses cost 1 over cost -5 for one job with two eligible workers. Add a genuine choice between negative and positive costs. This legacy coverage gap does not invalidate the new report requirement.
