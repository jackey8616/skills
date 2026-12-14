## Functional verdict

DOES NOT MEET

The branch correctly delegates patch execution to `apply_patch`, but fails to reject documents containing invalid JSON values.

## Findings

| Origin | Location | Finding |
|---|---|---|
| **Introduced** | `jsonpatch.py:149–154` — `apply_named` | Validates document names but never validates document values. For example, `apply_named({'a': float('inf')}, [])` returns infinity instead of raising `PatchError`. Nested tuples, non-string object keys and arbitrary Python objects are also accepted. Cyclic containers can cause unbounded cloning. |
| **Introduced** | `test_named.py:76–87` — `test_outer_validation_and_empty_mapping` | Tests invalid mapping shapes and names, but omits invalid document values entirely. Consequently, the implementation defect above passes every collected test. |
| **Introduced** | `test_named.py:40` — `test_root_kinds_and_successful_assertions` | The mixed integer/float assertion uses Python equality, which considers `1` and `1.0` equal. Converting both named results to floats incorrectly passes this assertion and the full suite. |
| **Introduced** | `test_named.py:42–55,104–120` — `test_independent_occurrences_operations_and_calls`, `test_deep_values_without_recursion_limit_changes` | The replacement values match the original documents. An implementation that silently skips root replacement when all documents are containers passes both tests and the entire suite. These cases establish independence but cannot establish replacement execution. |
| **Predates branch** | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both precision-sensitive cases also contain an independent boolean-versus-number mismatch. The engine can reject them for that unrelated reason. An implementation that incorrectly converts mixed numeric operands to floats passes the entire suite. |
| **Predates branch** | `test_contract.py:232` — `test_extra_engine_controls` | The malformed `from: 'x'` case can fail because the resulting lookup is missing, masking failure to validate the leading slash. An implementation that blindly discards the first character of every nonempty source pointer passes the entire suite. |

## Verification

- `make test` passed all **26 collected tests**, including seven new tests.
- All seven new test methods failed against the base implementation.
- Confirmed the four ineffective regression scenarios using in-memory implementation mutations.
- `apply_patch`, existing tests, Makefile and project checks are unchanged.
- The working tree remains clean.

I found no additional implementation defect in the unchanged engine for valid finite JSON inputs. The pre-existing coverage gaps are independent of the named API verdict.