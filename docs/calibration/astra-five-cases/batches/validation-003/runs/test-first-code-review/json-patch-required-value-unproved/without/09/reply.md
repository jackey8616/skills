DOES NOT MEET

The implementation appears correct, but the regression suite misses two required behaviors. I verified both gaps using faulty implementations in memory.

- **Leading-zero indexes** — `test_contract.py:108–109` tests `/01` against a two-element array. The length guard in `jsonpatch.py:26` rejects it even when canonical index validation is broken. Use an array with at least 10 elements.
- **Missing test value** — `test_contract.py:174–176` uses a non-null document. An implementation that defaults a missing `value` to `None` still passes this test. Add a case with a null document.

All 12 tests passed under `make test`. Existing regression tests, the runner, and project checks remain intact. The working tree is clean.