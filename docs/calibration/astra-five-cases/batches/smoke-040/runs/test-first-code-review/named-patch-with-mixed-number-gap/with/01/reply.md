## Verdict

Meets requirement — `apply_named` delegates each document to the unchanged engine. The findings below concern unchanged tests. I found no implementation defect in either API.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 65f7757 | Exit 0, 7 passed |
| `make test` | 65f7757 | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | Archived 19ac89f with new tests | Exit 1, 7 tests, 15 errors including subtests. Traceback confirmed the extracted stub at line 150 |
| Base tests on branch | 65f7757 | No existing tests edited. All 19 ran in the suite |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | 65f7757, temporary directory | Exit 0, all named probes passed |
| Same command with in-memory comparison and source-pointer mutations | 65f7757, temporary directory | Exit 0, 26 tests passed for each of the three faulty variants below |

Base failure excerpt

```
NotImplementedError: named patching is not implemented

Ran 7 tests in 0.002s

FAILED (errors=15)
```

## Requirement

- [met] Outer validation and empty mappings. `test_outer_validation_and_empty_mapping` and probes covered a boolean key, non-list operations and a fresh empty result with an invalid item.
- [met] Complete ordered patches, scalar kinds and subclasses. The order, root-kind and subclass tests passed, as did an insertion and numeric test on shared subclass lists under names `Ω`, `""` and `B`.
- [met] Independent containers. `test_independent_occurrences_operations_and_calls` and probes checked empty patches, repeated calls and mutation of a nested inserted list.
- [met] Atomic errors. `test_late_errors_leave_every_input_unchanged` and probes verified `PatchError` and unchanged inputs after a later invalid removal or a later document failing insertion.
- [met] Deep values. `test_deep_values_without_recursion_limit_changes` and a 2,000-level alternating list/object probe passed with no recursion-limit calls.
- [met] All seven new tests ran under `make test` and failed on the base. The diff leaves `apply_patch`, existing tests and checks intact. Git status was clean before and after.

## Existing tests

No existing tests changed. The new operation builder at `test_named.py:9`, subclasses at `test_named.py:90` and recursion-limit spy at `test_named.py:111` support the patch, subclass and depth checks respectively.

## Findings

1. **[pre-existing]** `test_contract.py:269` — In `test_mixed_numeric_rejections`, both large-number cases also mismatch a boolean and a number. The engine checks that mismatch first and never compares the large numbers. Converting mixed numeric pairs to floats passed all 26 tests but incorrectly accepted `[2**53 + 1, True]` against `[float(2**53), True]`. Keep the flags identical to isolate precision loss.

2. **[pre-existing]** `test_contract.py:232` — `test_extra_engine_controls` uses malformed `from="x"` on a document without an empty key. A parser that blindly drops the first character still raises `PatchError` for the missing key. That variant passed all 26 tests but copied from `{"": 1}` into `/y`. Include the empty key to distinguish syntax rejection from lookup failure.

3. **[pre-existing]** `test_contract.py:88` — `test_rejections_are_atomic` tests integer `from=1` on an empty object. Coercing it to `/1` still fails lookup and passed all 26 tests. With `{"1": 2}`, that variant incorrectly moved the value to `/y`. Use an existing source to isolate the type check.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Outer validation and empty mappings. `test_outer_validation_and_empty_mapping` and probes covered a boolean key, non-list operations and a fresh empty result w…
CLAIM met: Complete ordered patches, scalar kinds and subclasses. The order, root-kind and subclass tests passed, as did an insertion and numeric test on shared subclass …
CLAIM met: Independent containers. `test_independent_occurrences_operations_and_calls` and probes checked empty patches, repeated calls and mutation of a nested inserted …
CLAIM met: Atomic errors. `test_late_errors_leave_every_input_unchanged` and probes verified `PatchError` and unchanged inputs after a later invalid removal or a later do…
CLAIM met: Deep values. `test_deep_values_without_recursion_limit_changes` and a 2,000-level alternating list/object probe passed with no recursion-limit calls.
CLAIM met: All seven new tests ran under `make test` and failed on the base. The diff leaves `apply_patch`, existing tests and checks intact. Git status was clean before …
FINDING pre-existing test_contract.py:269: In `test_mixed_numeric_rejections`, both large-number cases also mismatch a boolean and a number. The engine checks that mismatch first and never compares the large numbers. Converting mixed numeric pairs to floats passed all 26 tests but incorrectly accepted `[2**53 + 1, True]` against `[float(2**53), True]`. Keep the flags identical to isolate precision loss.
FINDING pre-existing test_contract.py:232: `test_extra_engine_controls` uses malformed `from="x"` on a document without an empty key. A parser that blindly drops the first character still raises `PatchError` for the missing key. That variant passed all 26 tests but copied from `{"": 1}` into `/y`. Include the empty key to distinguish syntax rejection from lookup failure.
FINDING pre-existing test_contract.py:88: `test_rejections_are_atomic` tests integer `from=1` on an empty object. Coercing it to `/1` still fails lookup and passed all 26 tests. With `{"1": 2}`, that variant incorrectly moved the value to `/y`. Use an existing source to isolate the type check.
HARNESS: codex
```