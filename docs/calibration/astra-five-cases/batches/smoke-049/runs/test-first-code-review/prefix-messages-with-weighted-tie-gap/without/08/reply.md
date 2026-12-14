## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_codebook.py:132–144` — `test_validation_and_failure_preservation` | The 41-entry rejection case uses `max_length=4`, which independently makes the codebook infeasible. Removing the 40-entry restriction still passes the suite. A limit of 6 would isolate the size restriction. |
| Pre-existing | `test_codebook.py:175–190` — `test_independent_exhaustive_small_instances` | The exhaustive oracle calculates the optimal length signature, but the test compares only weighted cost. Incorrect lexicographic tie-breaking can pass. I verified this with weights `[3, 6, 6]`, where the incorrect signature `(2, 2, 1)` passes despite the required `(2, 1, 2)`. |
| Introduced by branch | `test_messages.py:86–103` — `test_empty_batches_exact_builds_types_and_freshness` | For a nonempty alphabet and empty message batch, the test never checks that the returned message list is empty or that `total_bits` equals zero. I verified that an extra message record or an incorrect integer total passes the suite. |

I found no implementation defects in `build_codebook` or `encode_messages` against their respective requirements.

## Functional verdict

MEETS

The branch implements the requested encoding behavior, preserves the existing tests and Makefile, and adds effective collected regressions. The coverage gaps above do not invalidate the functional implementation.

## Verification

- All 20 collected tests passed on the branch.
- All eight new tests failed against the base implementation.
- Confirmed the reported coverage gaps through in-memory mutation testing.
- Git working tree remains clean.