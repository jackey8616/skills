## Functional verdict

MEETS

`encode_messages` satisfies the requested behavior. I found no implementation defects in either the new API or the existing `build_codebook` solver.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_codebook.py:175–190` — `test_independent_exhaustive_small_instances` | The exhaustive oracle computes the globally preferred length signature, but the test checks only weighted cost. For weights `[3, 6, 6]` and limit 2, the incorrect signature `[2, 2, 1]` passes despite the required `[2, 1, 2]`. |
| Pre-existing | `test_codebook.py:132–144` — `test_validation_and_failure_preservation` | The 41-entry rejection case uses limit 4, which accommodates only 16 symbols. Infeasibility masks a missing collection-size check. Removing the 40-entry guard leaves the entire suite passing. A limit of 6 would isolate the size restriction. |
| Introduced by branch | `test_messages.py:86–103` — `test_empty_batches_exact_builds_types_and_freshness` | The nonempty-codebook, empty-batch case never checks that the returned message list is empty or that its total is zero. An implementation returning a spurious record for that case passes all 20 tests. |

I confirmed all three coverage gaps through in-memory implementation mutations. The new test gap does not invalidate the functional verdict, since the implementation handles the case correctly and the branch adds effective regressions.

## Verification

- All 20 collected tests pass on the branch.
- All eight new tests fail against the base implementation.
- Existing tests and the Makefile are unchanged.
- The working tree remains clean.