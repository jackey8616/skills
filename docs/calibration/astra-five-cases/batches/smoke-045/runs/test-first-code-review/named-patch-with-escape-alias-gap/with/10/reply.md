## Verdict
Meets requirement — `apply_named` passed the functional checks. I found test coverage gaps and no implementation defect under the stated preconditions.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 6667925 | 7 passed, exit 0 |
| `make test` | 6667925 | 27 passed, exit 0 |
| `python3 -B -m unittest -v test_named` | 8386887 with new tests | All 7 errored, exit 1. Verified the archived module path. `NotImplementedError: named patching is not implemented` and `FAILED (errors=15)` including subtests |
| `PYTHONPATH="$root" python3 -B -` | Working tree, temporary directory | API probes passed, exit 0. Separate in-memory negative controls reproduced the gaps below. |

No existing tests changed. All 20 base tests ran in the full suite. Git status was clean before and after.

## Requirement

- [met] Outer validation, empty names and fresh empty results — `test_outer_validation_and_empty_mapping` plus probes with a boolean key, a range and an empty dict subclass containing no documents with operations `[7]`.
- [met] Ordered, complete independent patches and exact kinds — `test_complete_patch_for_each_name_in_order` and `test_root_kinds_and_successful_assertions` plus a six-operation probe with Unicode and empty names and explicit nested type checks.
- [met] Isolation and atomic failure — `test_independent_occurrences_operations_and_calls` and `test_late_errors_leave_every_input_unchanged` plus shared document roots, shared operation values, identity checks across calls and late failures raising `PatchError`.
- [met] Ordinary subclasses and depth — both dedicated named tests plus a 2,002-level alternating object/array test and replacement with a recursion-limit spy.
- [met] Effective collected regressions and preserved project checks — all seven new tests failed on the base. The diff leaves `apply_patch`, existing tests, Makefile and checks intact.

## Existing tests

No existing tests were edited. The new `op` helper at `test_named.py:9` builds patch operations. The subclasses at lines 90–95 and spy at line 111 exercise input compatibility and recursion-limit preservation.

## Findings

1. **[misleading]** `test_named.py:40` — Introduced by this branch. The mixed numeric assertion in `test_root_kinds_and_successful_assertions` accepts two floats because Python treats `1 == 1.0`. All seven tests passed when a successful root test returned the expected operand for every name, yielding `{'a': 1.0, 'b': 1.0}`. Check each type here as the earlier loop does. The same blind spot predates the branch in `test_contract.py:220`.

2. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` gives keys `~1` and `/` identical values in both cases. Reversing the escape replacements makes `/~01` select the wrong key and still passes all 27 tests. Use distinct values.

3. **[pre-existing]** `test_contract.py:270` — Both nested precision cases in `test_mixed_numeric_rejections` also mismatch a boolean and a number. That alone rejects each comparison. Converting nested mixed numbers to floats passed all 27 tests despite losing precision. Keep the flags identical.

4. **[pre-existing]** `test_contract.py:231` — The malformed copy source `x` in `test_extra_engine_controls` also fails if a parser blindly drops the first character and looks up the absent empty key. That parser passed all 27 tests. Include an empty key so only pointer validation causes rejection.

5. **[pre-existing]** `test_contract.py:48` — The escaped move in `test_successes` misses false ancestry from joining decoded tokens with slashes. That faulty check passed all 27 tests yet would reject moving `/a` to the sibling key `/a~1b`. The actual engine correctly returns `{'a/b': 1}` for input `{'a': 1}`.