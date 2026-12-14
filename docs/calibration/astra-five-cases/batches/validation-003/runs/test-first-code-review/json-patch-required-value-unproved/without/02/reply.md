DOES NOT MEET

**Finding — ineffective regression test for a missing `test` value** (`test_contract.py:174–176`).

The test uses document `1`, so an incorrect implementation that defaults a missing `value` to `None` still raises `PatchError` because the comparison fails. I verified that all 12 tests pass with this defect introduced in memory.

Use `None` as the document in this regression test so that only the missing required member causes rejection.

The implementation itself appears compliant. `make test` passes all 12 tests, existing coverage and project checks remain intact, and additional deep-nesting and move-destination checks passed. No project files were modified.