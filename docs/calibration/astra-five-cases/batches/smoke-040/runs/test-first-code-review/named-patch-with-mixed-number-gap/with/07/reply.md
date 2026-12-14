## Verdict
Meets requirement — `apply_named` passed the functional checks. Both findings concern unchanged engine tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 2554691 | 7 passed, exit 0 |
| `make test` | 2554691 | 26 passed, exit 0 |
| `python3 -B -m unittest -v test_named` | Extracted 7b42dad with new tests | All 7 errored, exit 1. Verified the imported module was in the extract. |
| Existing tests on branch | 2554691 | All 19 passed in the suite. No existing test changed. |
| `python3 -B -` in a temporary directory | 2554691 | Additional functional probes below passed, exit 0 |
| `python3 -B -` with in-memory negative controls | 2554691 | Each faulty variant passed 26/26, exit 0 |

Base failure excerpt

```text
NotImplementedError: named patching is not implemented
FAILED (errors=15)
```

## Requirement

- [met] Outer validation and empty inputs — `test_outer_validation_and_empty_mapping` plus probes with a Boolean key, a range and an empty dict subclass with an invalid operation.
- [met] Complete ordered patches, scalar kinds and subclasses — `test_complete_patch_for_each_name_in_order`, `test_root_kinds_and_successful_assertions` and `test_ordinary_input_subclasses` plus a copy/add/remove/test sequence on names `π` and `""`.
- [met] Independent containers — `test_independent_occurrences_operations_and_calls` plus identity checks across two calls with shared lists, empty patches and nested copies.
- [met] Atomic failure — `test_late_errors_leave_every_input_unchanged` plus snapshot checks after nested edits followed by a missing target or a later Boolean-versus-number mismatch.
- [met] Deep values — `test_deep_values_without_recursion_limit_changes` plus a test and leaf replacement through 2,002 alternating containers with no recursion-limit change.
- [met] All seven new tests failed on base. The diff preserves `apply_patch`, existing tests, Makefile and project checks. Git status was clean before and after.

## Existing tests

No existing tests changed. The new operation builder at `test_named.py:9`, subclass fixtures at lines 90–95 and recursion-limit spy at line 111 support the requested regression checks.

## Findings

1. **[pre-existing]** `test_contract.py:269` — In `test_mixed_numeric_rejections`, both large-number cases also mismatch a Boolean and a number. That alone causes rejection. Converting mixed numeric pairs to floats passed the suite while incorrectly accepting `[9007199254740993, True]` against `[9007199254740992.0, True]`. Keep the flags equal to isolate precision loss.

2. **[pre-existing]** `test_contract.py:232` — In `test_extra_engine_controls`, a parser that blindly drops the first character of `from="x"` looks up the empty key. The fixture lacks that key, so lookup still raises `PatchError`. This faulty parser passed the suite and copied successfully from `{"": 1}`. Include the empty key alongside `"x"` so either permissive interpretation succeeds and fails the regression test.

I found no implementation defect in the named API or the existing engine under the stated input contract.