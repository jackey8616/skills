DOES NOT MEET

**Blocking issue — `tests/days_check.py`** is excluded from `unittest` discovery because its filename doesn't match `test*.py`. Consequently, `make test` runs only the three existing tests.

Both requested behaviors are implemented correctly. When run explicitly, both new tests pass on the branch and fail on the base implementation with `ValueError`.

**Fix:** Rename `tests/days_check.py` to `tests/test_days.py` so the project test command collects and executes both regression tests.