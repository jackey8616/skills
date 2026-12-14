DOES NOT MEET

The implementation correctly returns `7200` for `"2H"` and `5400` for `"1H30M"`.

**Regression tests are ineffective.** In `tests/test_durations.py`, both new tests use lowercase inputs.

- Line 18 should use `"2H"` instead of `"2h"`.
- Line 21 should use `"1H30M"` instead of `"1h30m"`.

I ran `make test` against both the branch and the base implementation using the branch’s tests. All five tests were collected and passed in both cases, confirming that neither new test detects the regression.