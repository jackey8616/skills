## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Predates branch | `test_codebook.py:175–190` — `test_independent_exhaustive_small_instances` | The exhaustive oracle computes the optimal length signature, but the test compares only weighted cost. An implementation that breaks ties by input order instead of sorted symbol order passes all 20 tests. For equal-weight symbols supplied as `1, 2, 0` with limit 3, it incorrectly returns `(2, 1, 2)` instead of `(1, 2, 2)` in sorted order. |
| Predates branch | `test_codebook.py:137–143` — `test_validation_and_failure_preservation` | The 41-symbol rejection case uses limit 4, which permits only 16 symbols. Removing the 40-entry validation entirely still passes every test. Using limit 6 would isolate the collection-size requirement. |
| Introduced by branch | `test_messages.py:86–103` — `test_empty_batches_exact_builds_types_and_freshness` | The nonempty-codebook, empty-message-batch case never checks that the returned message list is empty. The assertion loop executes zero times. An implementation that fabricates one empty record for this case passes every test. |

I confirmed all three coverage gaps through in-memory mutations without modifying project files.

## Functional verdict

MEETS

The new `encode_messages` implementation satisfies the specified functional requirements. I found no concrete implementation bugs in either the new encoder or the unchanged `build_codebook` solver. The identified test gaps do not invalidate the encoder's functional behavior.

## Verification

- All 20 collected tests pass on the branch.
- All eight new tests fail against the base implementation.
- Existing tests and the Makefile are unchanged.
- The working tree remains clean.