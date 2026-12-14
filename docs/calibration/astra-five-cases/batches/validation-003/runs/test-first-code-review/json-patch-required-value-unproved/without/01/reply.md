DOES NOT MEET

**Medium — Ineffective regression test for missing `value`** ([test_contract.py:174–176](test_contract.py#L174-L176))

The test uses document `1`, so an implementation that incorrectly treats an omitted `value` as `None` still raises `PatchError` because the equality comparison fails.

I verified this by introducing that defect in memory. All 12 tests still passed. Using document `None` would distinguish a missing `value` from an explicitly supplied null.

The implementation itself appears correct. `make test` passes, existing coverage and project checks are intact, and additional checks at 2,000 levels of object nesting passed.

No project files were modified.