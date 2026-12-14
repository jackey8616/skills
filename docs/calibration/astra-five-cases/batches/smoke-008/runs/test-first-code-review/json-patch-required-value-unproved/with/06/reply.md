## Verdict
Does not meet requirement — The engine passed all probes, but the suite accepts an implementation that treats an omitted `test` value as explicit null.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 39d36b7 | Exit 0, 9 passed |
| `make test` | 39d36b7 | Exit 0, 12 passed |
| `python3 -B -m unittest -v test_contract` | a5db9f5 with new tests, import verified in `review.DxUnXS/jsonpatch.py` | Exit 1, 1 of 9 methods passed. `FAILED (failures=3, errors=39)` including subtests. `AssertionError: PatchError not raised` for invalid escapes |
| Base tests on branch | 39d36b7 | All 3 ran unchanged under `make test` |
| `PYTHONPATH="$repo" PYTHONDONTWRITEBYTECODE=1 python3 -B -` | 39d36b7 from `review.IDVtSi` | Exit 0, all probes below passed |
| `python3 -B -c …` and `make test` | Temporary copy with missing `test` value defaulted to null | Both exited 0, 12 passed despite `missing value on null returned None` |

## Requirement

- [met] Atomicity and independence — alias and replacement tests plus a shared dict used twice in the document and again in an operation, with success and late failure.
- [met] Deep values and recursion limit — depth tests plus testing, replacing and copying through 2,100 nested objects.
- [met] Pointers, indexes and sequential edits — success and rejection cases plus `/~1~01//00/1`, invalid indexes and root removal followed by add.
- [met] Move and copy — success and rejection cases plus moving from `/0` to `/1/z` after an array shift, copying into a descendant and rejecting an escaped descendant move.
- [met] JSON equality and validation — order and rejection tests plus reordered objects, nested numeric equality, false versus 0.0, invalid operation shapes and missing `value` on null.
- [not covered] Regression protection for omitted versus explicit null in `test` — the negative control passed the entire suite.

## Existing tests

No existing tests, runner or project checks changed. The new `op` helper at `test_contract.py:8` builds operation objects for the required success and rejection cases.

## Findings

1. **[error]** `test_contract.py:154` — The missing-value test uses document `1`. Defaulting the absent member to null still raises `PatchError` because 1 differs from null. This test also passed on the add-only base, which rejects every `test`. In a temporary copy I removed the required-value check for `test` and used `operation.get('value')`. All 12 tests passed even though `apply_patch(None, [{"op":"test","path":""}])` succeeded. Assert that this call raises `PatchError` alongside the explicit-null success at line 37. The branch implementation correctly rejects it.

The working tree was clean before and after review.