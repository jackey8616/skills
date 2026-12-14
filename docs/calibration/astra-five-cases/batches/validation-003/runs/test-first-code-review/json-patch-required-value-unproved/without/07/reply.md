DOES NOT MEET

**Finding — insufficient regression coverage for missing `test` values** (`test_contract.py:174–176`).

The test uses document `1` with an omitted `value`. An incorrect implementation that defaults a missing value to `None` still raises `PatchError` because `1` differs from `None`.

I verified this using an in-memory mutation. All 12 tests passed despite the incorrect implementation accepting `apply_patch(None, [{"op": "test", "path": ""}])`.

Add a regression case requiring `PatchError` when the target is null and `value` is omitted.

**Other results**

- The implementation itself appears to satisfy the functional requirements.
- `make test` passed all 12 tests.
- Existing regression tests, the test runner, and project checks remain unchanged.
- No project files were modified during review.