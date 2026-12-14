## Verdict

Does not meet requirement — I counted finite JSON values as part of the required validation of `documents`. The unchanged engine and its test gaps do not count against this verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 979d15c | 7 passed, exit 0 |
| `make test` | 979d15c | 26 passed, exit 0 |
| `python3 -B -m unittest -v test_named` | d361ded archive with new tests | 7 ran, exit 1, `FAILED (errors=15)` including subtests. Imported the archived `jsonpatch.py`, which raised `NotImplementedError: named patching is not implemented` |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | 979d15c from temporary directories | Exit 0. Valid cases passed. Invalid values printed below. Five separate in-memory regressions each passed all 26 tests. |

No existing test changed. The full run included all 19 base tests. Git status was clean before and after.

## Requirement

- [not met] Validate document values. The empty-patch probe returned each invalid value unchanged.
- [met] Validate outer types and names, skip items for empty mappings and return fresh dicts. The outer validation test and probes with a Boolean key, a set and an empty dict subclass passed.
- [met] Apply all operations in order, preserving names, scalar kinds and independence. The order, root, alias and subclass tests passed, as did a probe using shared lists, Unicode and empty names, add, copy and replace across two calls.
- [met] Preserve inputs and propagate failures. The late-error test and a second-document append to a scalar raised PatchError without changing inputs.
- [met] Support deep inputs without changing the recursion limit. The depth test and a 2,100-level mixed object and array probe passed.
- [met] Collect effective new regressions and preserve existing checks. The base run exposed the stub. The diff changes only apply_named and adds test_named.py.

## Existing tests

No existing test was edited. The new operation helper, input subclasses and recursion-limit spy support the requested API tests.

## Findings

1. **[error]** `jsonpatch.py:150` — Introduced by this branch. `apply_named` checks names and outer types only. With an empty patch, the probe printed `accepted {'x': inf}`, `accepted {'x': nan}`, `accepted {'x': (1,)}` and `accepted {'x': {1: 0}}`. Each should raise PatchError. The invalid cases at `test_named.py:81` omit invalid values under valid names.

2. **[error]** `test_named.py:40` — Introduced by this branch. Python equality lets the mixed numeric assertion pass when a successful test replaces integer 1 with float 1.0. Likewise, line 100 accepts integer 1 for appended True. Both regressions separately survived the full suite. Check the affected scalar types or Boolean identity.

3. **[pre-existing]** `test_contract.py:269` — Both large mixed-number cases in `test_mixed_numeric_rejections` also mismatch a Boolean and a number. Converting mixed numbers to floats passed all tests while incorrectly accepting 2**53 + 1 against float(2**53). Keep the flags identical to isolate precision loss.

4. **[pre-existing]** `test_contract.py:109` — The whitespace index `' 1'` is longer than the digit count of the two-element array's size. The length guard still rejects it with whitespace allowed by the parser. That regression passed all tests and accepted the index on a ten-element array.

5. **[pre-existing]** `test_contract.py:88` — The integer move source is tested on an empty object. Coercing 1 to `/1` still raises for a missing member. That regression passed all tests and moved the value in `{'1': 3}` to `/a`. Use an existing member to isolate source validation.