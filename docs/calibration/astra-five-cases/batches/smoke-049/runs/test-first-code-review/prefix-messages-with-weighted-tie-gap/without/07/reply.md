## Functional verdict

MEETS

`encode_messages` satisfies the requested behavior. I found no implementation defects in either the new API or the existing `build_codebook` solver.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_codebook.py:137–143` | The 41-symbol rejection case uses a length limit of 4, which independently makes the assignment infeasible. Removing the 40-symbol size check still passes the entire suite. Use a feasible limit such as 6. |
| Pre-existing | `test_independent_exhaustive_small_instances` (`test_codebook.py:183–190`) | The exhaustive oracle computes the optimal length signature, but the test compares only weighted cost. Incorrect tie-breaking can pass even when the oracle identifies the correct signature. |
| Pre-existing | `test_subclasses_extras_and_input_permutation` (`test_codebook.py:159–173`) | The expected result comes from the same implementation using the same extra field. A solver that consistently lets extra fields influence optimization can pass. Compare against equivalent entries without extras. |
| Introduced | `test_empty_batches_exact_builds_types_and_freshness` (`test_messages.py:86–103`) | The nonempty-alphabet, empty-batch case never checks the returned message count or total value. Returning a spurious message or nonzero total passes. The test also checks the type but not the value of the total for its one-bit messages. |
| Introduced | `test_empty_alphabet_and_singleton_counts` (`test_messages.py:20–32`) | Repeated singleton symbols are tested only with `max_length=0`. An implementation that incorrectly returns zero counts for singleton messages with positive limits passes the suite. |

I confirmed these coverage gaps using temporary implementation mutations. They are test weaknesses, not observed production failures.

## Verification

- All 20 collected tests passed on the branch.
- All eight new tests failed against the base implementation.
- Additional full-bound, positive-limit singleton, and empty-message checks passed.
- Existing tests and the Makefile are unchanged.
- The working tree remains clean.