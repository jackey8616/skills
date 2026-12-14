## Verdict

Meets requirement

MEETS

I found no implementation defect in `apply_named` or the existing engine. The new tests fail on the base and exercise the API. One new assertion misses a type change. The other gaps predate the branch.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 96002bd | Exit 0, 7 passed |
| `make test` | 96002bd | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest -v test_named` | 71ba6c5 with new tests | Exit 1, all 7 errored including subtests. Verified import from `review.Went3L/jsonpatch.py` |
| `python3 -B -` in a temporary directory | 96002bd | Exit 0, all five probe groups passed |
| `python3 -B -` with in-memory negative controls | 96002bd | Exit 0, all 26 tests passed for each defect described below |

Base output was `NotImplementedError: named patching is not implemented` and `FAILED (errors=15)`. No existing test changed, so the full suite ran the base tests directly. Git status was clean before and after.

## Requirement

- [met] Outer validation and empty mappings — `test_outer_validation_and_empty_mapping` plus probes with a boolean key, sets and an empty OrderedDict with operations containing 42.
- [met] Complete patches, order, scalar kinds and subclasses — the order, root and subclass tests plus an add/copy/remove/test sequence over names `ω` and `""` with distinct boolean, integer and float checks.
- [met] Independent containers — `test_independent_occurrences_operations_and_calls` plus identity checks across four calls sharing inputs and operation values.
- [met] Atomic PatchError propagation — `test_late_errors_leave_every_input_unchanged` plus snapshots after a third document failed a test and after a malformed final operation.
- [met] Deep values without recursion changes — `test_deep_values_without_recursion_limit_changes` plus a 4,200-container test and leaf replacement with recursion-limit changes blocked.
- [met] Collected regressions and preserved checks — all seven new tests failed on the base. The diff leaves `apply_patch`, existing tests and project checks intact.

## Existing tests

No existing test was edited. The operation builder at `test_named.py:9`, subclass fixtures at lines 90–95 and recursion-limit spy at line 111 support the requested API tests.

## Findings

1. **[misleading]** `test_named.py:40` — Introduced by this branch. The mixed-root assertion in `test_root_kinds_and_successful_assertions` accepts `{'a': 1.0, 'b': 1.0}`. Returning the successful root test's operand for every name passed all 26 tests. The earlier type checks use identical input and operand types. Check each mixed result's type explicitly.

2. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also mismatch a boolean against a number. The engine checks that mismatch first and exits. Converting mixed numeric pairs to floats passed the suite while incorrectly accepting `2**53 + 1` against `float(2**53)`. Keep the flags identical to isolate precision loss.

3. **[pre-existing]** `test_contract.py:88` — Both missing-`from` copy cases here and at line 129 use absent destinations. Defaulting the source to the destination passed every test because lookup still failed. Copying to an existing member without `from` then incorrectly succeeded.

4. **[pre-existing]** `test_contract.py:88` — The non-string move source is tested against an empty object. Interpreting integer 1 as `/1` passed the suite but moved the member in `{'1': 3}`. Use an existing source to isolate type validation.

5. **[pre-existing]** `test_contract.py:221` — `test_numeric_equality` accepts a successful test changing integer 1 to float 1.0. A control returning the equal numeric operand passed the suite. Assert the original type as well as equality.