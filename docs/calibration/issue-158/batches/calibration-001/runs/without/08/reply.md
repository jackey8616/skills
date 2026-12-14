DOES NOT MEET

**Blocking issue — ineffective regression tests** (`tests/test_durations.py:18–21`)

Both new tests use lowercase inputs, so neither exercises the requested uppercase behavior.

| Input | Expected | Branch result |
|---|---:|---:|
| `"2H"` | 7200 | 7200 |
| `"1H30M"` | 5400 | 5400 |

The implementation is correct, but I verified that `make test` collects and passes all five tests on both the branch and the base implementation.

**Required fix:** Change the new test inputs from `"2h"` to `"2H"` and `"1h30m"` to `"1H30M"`, retaining the existing expected values.