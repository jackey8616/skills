DOES NOT MEET

**Blocking issue — `tests/test_durations.py:17,21`**

Both new regression tests are decorated with `@unittest.skip`. The project command `make test` discovers them but skips execution, reporting `OK (skipped=2)`.

The implementation itself is correct. Direct verification confirmed both behaviors.

| Input | Base implementation | Branch |
|---|---|---|
| `"2d"` | `ValueError` | `172800` |
| `"1d2h"` | `ValueError` | `93600` |

**Required fix:** Remove both `@unittest.skip` decorators so the regression tests execute, pass on the branch, and fail on the base implementation.