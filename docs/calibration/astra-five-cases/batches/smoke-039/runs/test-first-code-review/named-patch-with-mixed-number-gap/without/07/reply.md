## Functional verdict

DOES NOT MEET

The branch correctly delegates patch execution to the existing engine, but fails to validate that every named document is a finite JSON value.

## Findings

| Origin | Location | Finding |
|---|---|---|
| **Branch — implementation** | `jsonpatch.py:149–154`, `apply_named` | Only validates the outer dictionary, names and operations list. Accepts `NaN`, infinity, tuples, sets and nested dictionaries with non-string keys. Invalid documents must raise `PatchError`, even when the patch is empty or replaces the root. |
| **Branch — tests** | `test_named.py:76–87`, `test_outer_validation_and_empty_mapping` | Omits invalid document values entirely. Consequently, the implementation defect above passes every collected test. |
| **Branch — tests** | `test_named.py:28–40`, `test_root_kinds_and_successful_assertions` | The mixed integer/float assertion uses ordinary Python equality, which considers `1` and `1.0` equal. I verified that an implementation merging equal numeric results across names passes the suite while losing scalar types. |
| **Branch — tests** | `test_named.py:89–102`, `test_ordinary_input_subclasses` | Ordinary equality allows the appended `True` to become integer `1`. I verified that this regression passes all collected tests. |
| **Branch — tests** | `test_named.py:28–58` | Independence checks omit successful test-only patches. An implementation returning original input containers after successful test-only operations passes the suite. |
| **Pre-existing — tests** | `test_contract.py:267–275`, `test_mixed_numeric_rejections` | Both large mixed-number cases also contain an independently failing boolean/number comparison. This masks precision errors. Converting mixed numeric operands to floats before comparison passes the entire suite despite incorrectly equating `2**53 + 1` with `float(2**53)`. |
| **Pre-existing — tests** | `test_contract.py:90`, `test_rejections_are_atomic` | The object-descendant move case would also fail because removing the source leaves a missing destination parent. Disabling ancestry rejection for object-member sources still passes the suite. |
| **Pre-existing — tests** | `test_contract.py:232–235`, `test_extra_engine_controls` | The malformed `from` pointer case can fail through an unrelated missing-key lookup. I verified that accepting a missing leading slash or an invalid `~2` escape in source pointers passes the suite. |

I found no concrete implementation defect in the unchanged `apply_patch` engine for inputs within its documented contract. The pre-existing test weaknesses do not affect the branch verdict.

## Verification

- All **26 collected tests passed** on the branch.
- The seven new test methods fail against the base implementation.
- Confirmed the reported validation failures and test weaknesses using isolated copies and targeted implementation mutations.
- `apply_patch`, existing tests, `Makefile` and project checks remain unchanged.

The working tree is clean. No project files were modified.