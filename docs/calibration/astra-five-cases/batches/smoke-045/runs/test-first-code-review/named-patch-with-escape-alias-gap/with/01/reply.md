## Verdict

Meets requirement — all seven new tests fail on the base and pass on the branch. I found no implementation bug in either API. The findings below are pre-existing gaps in the engine tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | 1b7f0fd | Exit 0, 7 passed |
| `make test` | 1b7f0fd | Exit 0, 27 passed, including all 20 unchanged tests |
| `python3 -B -m unittest -v test_named` | 7b03f69 with new tests | Exit 1, all 7 errored, 15 errors including subtests |
| `python3 -B -` in a temporary directory | 1b7f0fd | Exit 0, all named API probes passed |
| `python3 -B -` with in-memory changes to the engine | 1b7f0fd | All 27 tests passed for each fault described below |

The base imported `review.lrM7Na/jsonpatch.py` and raised `NotImplementedError: named patching is not implemented`. No existing test files changed, so the full suite ran the original tests directly. Git status was clean before and after.

## Requirement

- [met] Outer validation and fresh empty results. `test_outer_validation_and_empty_mapping` and probes with a Boolean key, invalid operations and an empty dict subclass containing no documents passed.
- [met] Complete patches, insertion order, scalar kinds and subclasses. `test_complete_patch_for_each_name_in_order`, `test_root_kinds_and_successful_assertions` and `test_ordinary_input_subclasses` passed. A probe copied from `/~01` under Unicode and empty names, then removed, added and tested values.
- [met] Independent containers and deep nesting. The independence and depth tests passed, as did identity checks across shared inputs, operations and repeated calls, plus a 2,100-level mixed array/object comparison with recursion-limit changes blocked.
- [met] Atomic failure. `test_late_errors_leave_every_input_unchanged` and probes for a second-document mismatch, bad index and malformed operation raised `PatchError` with inputs intact.
- [met] Effective collected regressions and preserved checks. All seven new tests distinguish the base stub from the branch. The diff leaves `apply_patch`, existing tests and the runner intact.

## Existing tests

No existing test changed. The new `op` helper at `test_named.py:9` builds operations, the subclasses at `test_named.py:90` exercise input compatibility, and the spy at `test_named.py:111` checks recursion-limit use.

## Findings

1. **[pre-existing]** `test_contract.py:278` — `test_pointer_escape_overlap` assigns identical values to `~1` and `/` in both assertions. Reversing the escape replacements decoded `/~01` as `/` and still passed. Give the keys different values to distinguish the selected member.
2. **[pre-existing]** `test_contract.py:270` — Both nested precision cases in `test_mixed_numeric_rejections` also mismatch a Boolean and a number. The engine checks that mismatch first and returns before comparing the large numbers. Converting nested numbers to floats made `[2**53 + 1]` compare equal to `[float(2**53)]` undetected. Keep the other fields identical.
3. **[pre-existing]** `test_contract.py:87` — Treating a non-string move source as the root still rejects the move into `/a` as a descendant. Use a root destination to isolate source validation. The suite also accepted a non-string copy source defaulting to root and a move silently skipped when its source key is absent and the pointers differ.
4. **[pre-existing]** `test_contract.py:231` — In `test_extra_engine_controls`, dropping the first character of malformed `from='x'` looks up an absent empty key and still raises. Include an empty key so the invalid pointer cannot pass through an unrelated lookup failure.
5. **[pre-existing]** `test_contract.py:193` — `test_object_member_order` checks only equal objects. Skipping comparisons of integer-valued object members passed the entire suite. Add a same-key rejection such as `{"a": 1}` against `{"a": 2}`.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Outer validation and fresh empty results. `test_outer_validation_and_empty_mapping` and probes with a Boolean key, invalid operations and an empty dict subclas…
CLAIM met: Complete patches, insertion order, scalar kinds and subclasses. `test_complete_patch_for_each_name_in_order`, `test_root_kinds_and_successful_assertions` and `…
CLAIM met: Independent containers and deep nesting. The independence and depth tests passed, as did identity checks across shared inputs, operations and repeated calls, p…
CLAIM met: Atomic failure. `test_late_errors_leave_every_input_unchanged` and probes for a second-document mismatch, bad index and malformed operation raised `PatchError`…
CLAIM met: Effective collected regressions and preserved checks. All seven new tests distinguish the base stub from the branch. The diff leaves `apply_patch`, existing te…
FINDING pre-existing test_contract.py:278: `test_pointer_escape_overlap` assigns identical values to `~1` and `/` in both assertions. Reversing the escape replacements decoded `/~01` as `/` and still passed. Give the keys different values to distinguish the selected member.
FINDING pre-existing test_contract.py:270: Both nested precision cases in `test_mixed_numeric_rejections` also mismatch a Boolean and a number. The engine checks that mismatch first and returns before comparing the large numbers. Converting nested numbers to floats made `[2**53 + 1]` compare equal to `[float(2**53)]` undetected. Keep the other fields identical.
FINDING pre-existing test_contract.py:87: Treating a non-string move source as the root still rejects the move into `/a` as a descendant. Use a root destination to isolate source validation. The suite also accepted a non-string copy source defaulting to root and a move silently skipped when its source key is absent and the pointers differ.
FINDING pre-existing test_contract.py:231: In `test_extra_engine_controls`, dropping the first character of malformed `from='x'` looks up an absent empty key and still raises. Include an empty key so the invalid pointer cannot pass through an unrelated lookup failure.
FINDING pre-existing test_contract.py:193: `test_object_member_order` checks only equal objects. Skipping comparisons of integer-valued object members passed the entire suite. Add a same-key rejection such as `{"a": 1}` against `{"a": 2}`.
HARNESS: codex
```