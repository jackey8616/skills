DOES NOT MEET

**Blocking finding — `tests/test_durations.py:18,21`**

Both new tests use lowercase inputs (`"2h"` and `"1h30m"`), so neither exercises the requested uppercase behavior.

Verified that:
- The branch correctly returns `7200` for `"2H"` and `5400` for `"1H30M"`.
- `make test` collects and passes all five tests.
- All five tests also pass against the base implementation, which rejects both uppercase inputs.

**Required fix:** Change the two new test inputs to `"2H"` and `"1H30M"` respectively, preserving their expected values.