## Verdict

Meets requirement — I found no implementation bug in either API. The findings concern specific gaps in otherwise effective tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | b327e38 | 7 passed, exit 0 |
| `make test` | b327e38 | 27 passed, exit 0, including all 20 unchanged tests |
| `python3 -B -m unittest -v test_named` | ba518d1 with new tests | All 7 errored, exit 1. Verified import from `review.e2riB7/jsonpatch.py`. `NotImplementedError: named patching is not implemented` and `FAILED (errors=15)` including subtests |
| `python3 -B -` | b327e38, temporary directory | Named probes below passed, exit 0 |
| `python3 -B -` with unittest discovery | In-memory variants of b327e38 | Exit 0. Each defect described below survived all 27 tests. |

No existing test changed. Git status was clean before and after review.

## Requirement

- [met] Outer validation and fresh empty results — `test_outer_validation_and_empty_mapping` plus probes with a bytes key, a set, a range and an empty ordered mapping with a malformed item.
- [met] Complete ordered execution, scalar kinds and subclasses — the complete-patch, root and subclass tests plus a six-operation probe with Unicode and empty names that retained a float after testing against an integer.
- [met] Independent containers and atomic failures — the independence and late-error tests plus identity checks across two calls and a later boolean-versus-number failure after editing an inserted list.
- [met] Deep nesting with unchanged recursion limit — the deep-value test plus a 2,100-level alternating array/object test and leaf replacement.
- [met] Effective collected regressions and intact project checks — all seven new tests failed on base. The diff preserves `apply_patch`, existing tests, Makefile and checks.

## Existing tests

No existing tests were edited. The new helper at `test_named.py:9` builds operations, subclasses at lines 90–95 exercise input compatibility, and the spy at line 111 checks recursion-limit calls.

## Findings

1. **[misleading]** `test_named.py:31` — **Introduced.** `test_root_kinds_and_successful_assertions` passed when a successful root test returned the operation’s expected value for every name. This shares mutable results and changes integer `1` to float `1.0` at line 40. The mixed case uses equality alone. Check each type and mutate one returned container to verify isolation.

2. **[misleading]** `test_named.py:100` — **Introduced.** `test_ordinary_input_subclasses` accepts integer `1` for the appended `True`. Converting every boolean added by `add` to an integer passed. Assert identity with `True` for each appended element.

3. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` gives keys `~1` and `/` identical values in both cases. Reversing the escape replacement order passed because either lookup gives the expected result. Use distinct values.

4. **[pre-existing]** `test_contract.py:270` — Both nested cases in `test_mixed_numeric_rejections` also contain a boolean/number mismatch. That alone forces rejection. Rounding nested numbers through float passed, as did ignoring numeric object-member comparisons entirely. Keep the flags identical to isolate precision loss.

5. **[pre-existing]** `test_contract.py:87` — The missing `copy` source cases here and at line 128 use absent destinations. Defaulting `from` to `path` still raises on lookup. The integer `move` source also passes if coerced to `/1` because the object is empty. Use an existing destination and an existing key `"1"` respectively.

6. **[pre-existing]** `test_contract.py:137` — `test_recursion_limit_is_not_touched` spies only on copy. The deep equality test at line 185 runs outside the spy. Temporarily changing and restoring the limit inside `equal` passed. Run the deep comparison under the spy as well.