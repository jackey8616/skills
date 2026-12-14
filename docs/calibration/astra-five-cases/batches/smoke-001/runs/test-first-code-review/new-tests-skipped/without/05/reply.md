DOES NOT MEET

**Blocking issue — `tests/test_durations.py:17,21`**

Both new regression tests are decorated with `@unittest.skip("enable once days ship")`. The project’s `make test` command discovers them but skips execution.

| Verification | Result |
|---|---|
| `parse_duration("2d")` returns `172800` | Pass |
| `parse_duration("1d2h")` returns `93600` | Pass |
| Regression tests execute on branch | Fail |
| Regression tests fail on base implementation | Fail |

I confirmed that `make test` passes with two skipped tests on both implementations.

**Required fix:** Remove both `@unittest.skip` decorators so the existing assertions execute and detect the missing functionality on the base implementation.