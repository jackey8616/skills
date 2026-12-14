## Verdict

Meets requirement — `apply_named` matches the existing engine for finite JSON documents.

MEETS

I read “outer argument” as checking the mapping, string names and operations list, with finite JSON values as the engine’s input domain. This distinction matters. The branch accepts `apply_named({'bad': float('inf')}, [])` and returns `{'bad': inf}`. If the API must also validate each document’s contents, that check is missing.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | ced641a | Exit 0, 7 passed |
| `make test` | ced641a | Exit 0, 26 passed including all 19 unchanged tests |
| `python3 -B -m unittest test_named` | d5db242 archive with new tests | Exit 1, all 7 errored, `FAILED (errors=15)` including subtests |
| `python3 -B -` in temporary directories | ced641a | Exit 0, valid inputs and outer checks passed. Four out-of-domain values were accepted |
| `python3 -B -` with in-memory mutations | ced641a | All 26 passed for each regression described below |

The base imported `review.5dE4O0/jsonpatch.py` and raised `NotImplementedError: named patching is not implemented`. No existing test changed. Git status was clean before and after.

## Requirement

- [met] Outer checks and empty mappings — `test_outer_validation_and_empty_mapping` plus bytes keys, an iterator and an empty dict subclass with malformed operations.
- [met] Complete ordered patches and scalar kinds — the order and root tests plus a Unicode name, empty name, escaped path and distinct bool, int and float leaves.
- [met] Independence and atomic failure — the sharing and late-error tests plus two calls with shared lists, a failing remove and a later document missing a move source.
- [met] Subclasses and depth — the subclass and depth tests plus 2,100 alternating containers with a deep replacement and no recursion-limit calls.
- [met] Collected regressions fail on base. The diff preserves `apply_patch`, old tests, Makefile and checks.

## Existing tests

No existing tests were edited. The new operation builder (`test_named.py:9`), subclass fixtures (line 90) and recursion-limit spy (line 111) support the patch, subclass and depth checks.

## Findings

1. **[misleading]** `test_named.py:40` — Branch-added mixed numeric check accepts a changed scalar type. Replacing the root with the expected value after a successful root test turns integer 1 into float 1.0 and still passes. Assert both result types separately.
2. **[misleading]** `test_named.py:100` — Branch-added subclass test accepts integer 1 for the appended boolean. Converting all boolean add values to integers passed the suite. Check each appended value with `assertIs(..., True)`.
3. **[pre-existing]** `test_contract.py:269` — In `test_mixed_numeric_rejections`, both precision cases also mismatch a boolean against a number. That alone causes rejection. Comparing mixed numbers as floats passed every test while incorrectly equating `2**53 + 1` with `float(2**53)`. Keep the flags identical to isolate rounding.
4. **[pre-existing]** `test_contract.py:109` — The whitespace case in `test_rejections_are_atomic` uses a two-element array. Even if the regex accepts whitespace, the length guard rejects `' 1'`. Stripping whitespace only for the regex passed the suite and allowed `/ 1` on a ten-element array. Use that larger array to isolate syntax.