## Functional verdict

DOES NOT MEET

The branch correctly delegates patch execution to `apply_patch`, but it does not reject documents containing invalid JSON values.

## Findings

| Origin | Location | Finding |
|---|---|---|
| **Introduced** | `jsonpatch.py:149–154`, `apply_named` | Validates document names but never validates document values. `apply_named({'a': float('inf')}, [])`, `apply_named({'a': (1,)}, [])` and `apply_named({'a': {3: None}}, [])` all succeed instead of raising `PatchError`. Cyclic containers can also cause unbounded cloning. |
| **Introduced** | `test_named.py:76–87`, `test_outer_validation_and_empty_mapping` | Tests invalid mapping types and names, but contains no invalid document values. Consequently, the implementation defect above passes the regression suite. |
| **Introduced** | `test_named.py:40`, `test_root_kinds_and_successful_assertions` | The mixed integer/float assertion uses Python equality, which treats `1` and `1.0` as equal. Returning both documents as floats passes this assertion despite violating scalar-kind preservation. |
| **Predates branch** | `test_contract.py:267–275`, `test_mixed_numeric_rejections` | Both large mixed-number cases also contain a boolean/number mismatch. That independent mismatch guarantees rejection even if numeric comparison incorrectly rounds through `float`. I verified that this faulty comparison passes all 26 tests. |
| **Predates branch** | `test_contract.py:124–134`, `test_additional_validation_controls` | The missing-`op` case targets an absent member. An implementation incorrectly defaulting a missing operation to `remove` still raises `PatchError` for the missing target. This mutation passes the entire suite. |
| **Predates branch** | `test_contract.py:88,129`, missing copy-source checks | Both missing-`from` copy cases use nonexistent destinations. An implementation incorrectly defaulting `from` to `path` still fails lookup and passes every collected test. |
| **Predates branch** | `test_contract.py:232`, `test_extra_engine_controls` | The malformed copy source `'x'` is tested against `{'x': 1}`. A parser that blindly discards the first character and looks up the empty key still raises `PatchError`. I confirmed this faulty parser passes the suite. |
| **Predates branch** | `test_contract.py:50,218–224`, numeric `test` assertions | Python equality masks changes between integer and float representations. An engine that replaces the target with the expected value after a successful `test` passes all 26 tests, even though `test` must leave the document unchanged. |

## Verification

- `make test` passed all 26 collected tests.
- All seven new test methods failed against the base implementation.
- Confirmed the identified regression weaknesses using in-memory mutations.
- `apply_patch`, existing tests, Makefile and project checks are unchanged.
- The working tree remains clean.

The pre-existing coverage deficiencies do not affect the functional verdict. The missing document-value validation independently prevents this branch from meeting the named API requirement.