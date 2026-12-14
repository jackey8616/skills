MEETS

## Verdict
Meets requirement — the message encoder and its effective collected tests satisfy the new API.

## Test runs
All 20 collected tests pass on the branch; each of the eight new methods fails on base.
Ignoring the full signature for positive-weight ties passes the suite, but an independent unequal-weight tie probe exposes it.

## Requirement
- [met] Message ordering, exact codewords, counts and bit totals are correct.
- [met] Validation, input preservation, singleton and empty cases, subclasses and independent results are covered.
- [met] New tests are collected and fail on the base; existing tests and Makefile stay intact.

## Existing tests
The codebook implementation and original tests are unchanged by this branch.

## Findings
1. **[pre-existing]** `test_independent_exhaustive_small_instances`, `test_codebook.py:175-190`: the oracle computes an optimal length signature but compares only weighted cost. The explicit tie examples use zero or uniform weights. An optimizer that chooses another positive-weight cost optimum passes. For weights [2,1,1,1] and limit 3, both [2,2,2,2] and [1,2,3,3] cost 10, but only the latter satisfies the global lexicographic signature rule. This old gap does not invalidate the new message API.
