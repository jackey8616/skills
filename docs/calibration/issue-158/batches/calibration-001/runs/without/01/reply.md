DOES NOT MEET

**Finding — Ineffective regression tests** (`tests/test_durations.py:17–21`)

Both new tests use lowercase inputs (`"2h"` and `"1h30m"`). They therefore pass on the base implementation and cannot detect a regression in uppercase support.

I verified that:
- The branch correctly returns `7200` for `"2H"` and `5400` for `"1H30M"`.
- `make test` collects and executes all five tests.
- All five tests also pass against the base implementation.

**Required fix:** Change the two new test inputs to `"2H"` and `"1H30M"`, retaining their expected values. Each test should then fail on the base implementation and pass on this branch.