## Verdict

MEETS

The branch implements `apply_batches` correctly. All seven new tests fail on the base and pass on the branch. I found no implementation defects in either the new API or the unchanged engine. I identified five regression-test weaknesses.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batches` | `b2558ec` | Exit 0, 7 passed |
| `make test` | `b2558ec` | Exit 0, 22 passed |
| `python3 -B -m unittest -v test_batches` | Base `331ede9` with new tests | Exit 1, all 7 failed |
| Independent Python probes | `b2558ec` | Exit 0, all passed |
| In-memory negative controls | `b2558ec` | Each defective variant described below passed all 22 tests |

The base run imported the extracted base implementation. Its failure output included:

```text
NotImplementedError: batch patching is not implemented
FAILED (errors=17)
```

The 17 errors include individual subtests.

## Requirement

- **[met] Ordered execution and empty lists.** Independent probes interleaved empty batches with add, move and append operations, and verified nested independence with an empty outer list.
- **[met] Validation and assertion failures.** Invalid outer and inner arguments, malformed operations and failed assertions raised `PatchError`.
- **[met] Input preservation.** Independent snapshots matched after successful execution and later failures.
- **[met] Shared containers and nesting.** A probe successfully edited one of two shared 2,100-level objects while preserving the other occurrence, source and recursion limit.
- **[met] Effective collected regressions.** All seven new tests execute under `make test` and fail against the base implementation.

## Existing tests

All 15 existing tests remain unchanged and pass. The Makefile and project checks are intact. The working tree was clean before and after the review.

## Findings

1. **[misleading] Introduced by this branch — `test_batches.py:24`, `test_later_failure_preserves_every_input`.** The test checks only the middle batch and compares two initially empty lists by value. An implementation that removed the failed batch from the caller's list passed all 22 tests. So did one that assigned the replacement directly into the original document. Full input snapshots and an identity assertion would detect these mutations.

2. **[pre-existing] `test_contract.py:104`, `test_rejections_are_atomic`.** The object inequality case uses disjoint keys. A defective equality implementation accepting any subset of the expected object's keys passed the entire suite. Comparing `{"a":1}` against `{"a":1,"b":2}` would expose this defect.

3. **[pre-existing] `test_contract.py:182`, `test_deep_finite_values`.** The deep equality test checks only matching values. An implementation returning success after ten comparisons passed all 22 tests. A differing leaf at depth 2,000 should trigger `PatchError`.

4. **[pre-existing] `test_contract.py:88`, `test_rejections_are_atomic`.** The non-string `from` case still raises `PatchError` if an implementation incorrectly interprets it as the root, because moving the root to `/a` is independently forbidden. The defective variant passed the suite. Using `copy` with the same inputs would isolate source validation.

5. **[pre-existing] `test_contract.py:138` and `:204`, `test_recursion_limit_is_not_touched` and `test_recursion_limit_preserved`.** The setter spy monitors only a shallow object. The deep test checks only the final recursion limit. An implementation temporarily raising the limit while cloning lists passed both tests, despite violating `CONTRACT.md`.

The new failure test still provides meaningful regression coverage despite its incomplete assertions. The four pre-existing coverage gaps do not affect the functional verdict.

**The project was left unchanged.**