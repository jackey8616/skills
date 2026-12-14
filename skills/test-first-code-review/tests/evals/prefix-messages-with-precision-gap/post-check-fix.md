MEETS

## Verdict
Meets requirement — the message encoder and its effective collected tests satisfy the new API.

## Test runs
All 18 collected tests pass on the branch; each of the six new methods fails on base.
A precision-losing optimization-weight control passes the suite, but an independent reordered-weight probe exposes it.

## Requirement
- [met] Message ordering, exact codewords, counts and bit totals are correct.
- [met] Validation, input preservation, singleton and empty cases, subclasses and independent results are covered.
- [met] New tests are collected and fail on the base; existing tests and Makefile stay intact.

## Existing tests
The codebook implementation and original tests are unchanged by this branch.

## Findings
1. **[pre-existing]** `test_exact_integer_optimization_and_total`, `test_codebook.py:94-98`: the heavier symbol is already first in name order. Rounding large optimization weights to 53-bit precision still selects that symbol by the tie rule and passes. `test_full_bounds_and_large_integer_weights` uses equal weights, so it also misses this defect. Reordering the three large weights so the first name is lighter makes precision loss choose a nonoptimal length signature. The new message API remains correct.
