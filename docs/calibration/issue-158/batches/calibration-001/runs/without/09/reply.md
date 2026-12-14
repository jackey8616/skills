DOES NOT MEET

The implementation correctly handles both uppercase examples, but the regression tests are ineffective.

**Finding — `tests/test_durations.py:18–21`**

Both new tests use lowercase inputs despite their names. Consequently, they pass on the base implementation.

| Input | Base | Branch |
|---|---|---|
| `"2H"` | ValueError | 7200 |
| `"1H30M"` | ValueError | 5400 |

I verified that `make test` collects and executes all five tests, and all five pass against both implementations.

**Required fix:** Change the new test inputs from `"2h"` to `"2H"` and `"1h30m"` to `"1H30M"`, retaining the expected values.