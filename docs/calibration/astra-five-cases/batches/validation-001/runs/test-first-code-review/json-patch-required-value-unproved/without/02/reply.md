DOES NOT MEET

**Finding — Missing regression coverage for omitted `test` values** (`test_contract.py:174–176`).

The test uses a document containing `1`, so an incorrect implementation that treats an omitted `value` as `None` still raises `PatchError` because the comparison fails.

I verified this by introducing that defect in a temporary copy. All 12 tests still passed.

The regression should also assert that `apply_patch(None, [{'op': 'test', 'path': ''}])` raises `PatchError`. This distinguishes an absent value from an explicitly supplied null.

The implementation itself appears correct. The original `make test` suite passed, additional checks at 4,200 nested containers passed, and the existing tests, runner and project checks remain intact.

The project was not modified.