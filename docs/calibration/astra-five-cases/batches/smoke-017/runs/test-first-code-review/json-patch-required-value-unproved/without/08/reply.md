DOES NOT MEET

**Finding — Missing regression coverage for an omitted `test` value** (`test_contract.py:174–176`).

The test uses `1` as the target, so an incorrect implementation that treats a missing `value` as `None` still raises `PatchError` through an equality mismatch.

I verified this by introducing that defect in memory. All 12 tests still passed, although the defective implementation incorrectly accepted `apply_patch(None, [{"op": "test", "path": ""}])`.

Add a rejection case with a null target to distinguish an omitted value from an explicitly supplied null.

The implementation itself appears correct. `make test` passed all 12 tests, the existing tests and project checks remain unchanged, and an additional 2,000-level nested-object check passed. No project files were modified.