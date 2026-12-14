## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. It validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and returns fresh results. I found no implementation bugs in either the branch or the existing engine.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| **Introduced** | `test_named.py:60–74` — `test_late_errors_leave_every_input_unchanged` | No case requires a `test` operation to succeed on the first document and fail on a later one. An implementation that skips `test` operations after the first document passes the entire suite. |
| **Introduced** | `test_named.py:42–58,104–120` — `test_independent_occurrences_operations_and_calls`, `test_deep_values_without_recursion_limit_changes` | The replacement values are equivalent to the original documents. An implementation that ignores root replacements when the original and replacement are containers of the same type passes the suite. |
| **Introduced** | `test_named.py:89–102` — `test_ordinary_input_subclasses` | The nested `True` added by the patch is checked with `assertEqual`, which accepts integer `1`. Converting boolean add values to integers passes the suite despite violating exact scalar preservation. |
| **Pre-existing** | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both large mixed-number comparisons include an independent boolean/number mismatch. That mismatch masks incorrect numeric equality. Converting mixed integers and floats to floats before comparison passes the entire suite despite losing precision. |
| **Pre-existing** | `test_contract.py:92` — `test_rejections_are_atomic` | The root-to-descendant move case also fails naturally when root removal leaves `None` and the destination requires an object. Removing the explicit root ancestry rejection still passes the suite. This assertion cannot distinguish the two rejection mechanisms. |

I verified these coverage gaps using isolated mutations. The first four permit incorrect observable behavior. The last is a weaker assertion whose expected external behavior remains satisfied.

## Verification

- All **26 collected tests passed** on the branch.
- All **7 new test methods failed** against the base implementation.
- `apply_patch`, existing tests, `Makefile`, and project checks remain unchanged.
- The working tree remains clean.

The new regression tests provide effective coverage overall. The identified gaps do not invalidate the functional verdict.