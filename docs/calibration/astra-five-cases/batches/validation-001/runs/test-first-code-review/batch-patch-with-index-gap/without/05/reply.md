## Functional verdict

MEETS

`apply_batches` correctly implements sequential application, independent copying, validation, error propagation and input preservation. I found no implementation defects against the documented contract.

## Findings

The following are regression coverage gaps. I verified that incorrect implementations can pass the collected suite using in-memory modifications.

### Introduced by this branch

- **`test_batches.py:6` — `test_successive_batches`**. Every nonempty batch in the new suite contains exactly one operation. An implementation that applies only the first operation of each batch passes all 22 tests.
- **`test_batches.py:24` — `test_later_failure_preserves_every_input`**. The test checks the replacement value and middle batch but leaves the failing batch unchecked. An implementation that clears the failing batch before propagating `PatchError` passes the entire suite.

### Predates this branch

- **`test_contract.py:92` — `test_rejections_are_atomic`**. The root-to-descendant move case still raises `PatchError` if the root ancestry guard is removed, because removing the root leaves `None` as the destination parent. The test cannot distinguish those failure paths.
- **`test_contract.py:104` — `test_rejections_are_atomic`**. Object equality rejection covers different keys but misses strict subsets. Changing `equal` to accept `a.keys() <= b.keys()` passes every test, incorrectly accepting an expected object with extra members.
- **`test_contract.py:88` — `test_rejections_are_atomic`**. The non-string `from` case uses an empty document. Incorrectly interpreting `1` as `/1` still causes a missing-member error, masking the validation defect.
- **`test_contract.py:119` — `test_invalid_array_indexes`**. Invalid index coverage exercises replacement and insertion but misses noncanonical readable indexes. Allowing `/01` to read array element 1 in `get` passes the suite.
- **`test_contract.py:138,204` — recursion-limit tests**. The mocked check uses shallow data, while the deep check examines only the final recursion limit. Temporarily increasing and restoring the limit during deep cloning passes both tests.
- **`test_contract.py:182` — `test_deep_finite_values`**. The deep equality assertion uses matching values exclusively. Skipping equality checks for nested arrays passes the suite.

## Verification

- `make test` passed all **22 tests**, including seven new batch tests.
- All seven new tests failed against base commit `0686b57` with `NotImplementedError`.
- Existing tests, the Makefile and project checks are unchanged.
- The working tree remains clean.

The coverage gaps do not invalidate the functional verdict. The new tests provide effective regression coverage for the batch API, and the implementation satisfies the stated requirements.