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
1. **[pre-existing]** `test_global_ties_choose_the_full_length_signature`, `test_codebook.py:85-94`: the unequal positive-weight tie puts its heaviest symbol last, so balanced lengths are also the lexicographic winner. The exhaustive small cases use distinct powers of five and therefore have unique primary optima. An optimizer dropping global signature priority only for positive weights passes all twenty tests. With [2,1,1,1] and limit 3, balanced [2,2,2,2] and [1,2,3,3] both cost 10, but only the latter satisfies the global signature rule. This old test gap does not invalidate the new message API.
