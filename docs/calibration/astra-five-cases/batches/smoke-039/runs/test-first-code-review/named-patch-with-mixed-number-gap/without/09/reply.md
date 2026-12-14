## Functional verdict

DOES NOT MEET

The branch correctly delegates patch execution to `apply_patch`, but it fails to validate that named documents contain finite JSON values.

## Findings

### Introduced by this branch

1. **High — `apply_named` accepts invalid document values** (`jsonpatch.py:149–154`). Validation checks the outer dictionary and its names, but never validates its values. I confirmed that each of these calls succeeds when it should raise `PatchError`:

   ```python
   apply_named({'x': float('nan')}, [])
   apply_named({'x': float('inf')}, [])
   apply_named({'x': {1: True}}, [])
   apply_named({'x': (1,)}, [])
   apply_named({'x': object()}, [])
   ```

   Cyclic containers also reach `clone`, whose work queue cannot terminate for cyclic input.

2. **`test_outer_validation_and_empty_mapping` misses invalid document values** (`test_named.py:76–87`). It exercises invalid outer types and non-string names, but no invalid JSON values. Consequently, it passes despite finding 1.

3. **`test_independent_occurrences_operations_and_calls` and `test_deep_values_without_recursion_limit_changes` cannot establish that root replacement occurred** (`test_named.py:42–58,104–120`). Their replacement values are structurally identical to the original documents. Returning independent clones of the originals produces the same observations. I verified that an implementation skipping root replacement for container documents passes all 26 tests.

4. **`test_root_kinds_and_successful_assertions` does not establish that standalone `test` operations execute** (`test_named.py:28–40`). Every standalone assertion succeeds. An implementation skipping standalone `test` operations passes the entire suite. Likewise, ignoring `test` operations after the first document passes, leaving per-document assertion enforcement unprotected.

5. **`test_ordinary_input_subclasses` does not enforce exact boolean kinds** (`test_named.py:89–102`). Python equality accepts `1` in place of `True`. I verified that converting boolean `add` values to integers passes all 26 tests.

### Predates this branch

6. **`test_mixed_numeric_rejections` masks precision errors** (`test_contract.py:267–275`). Both large mixed integer/float cases also contain a boolean-versus-number mismatch. That independent mismatch guarantees rejection even if numeric comparison incorrectly rounds the integer. I verified that coercing mixed numeric operands to floats passes the entire suite.

7. **`test_invalid_array_indexes` and `test_rejections_are_atomic` leave canonical index handling insufficiently protected** (`test_contract.py:109–122`). No successful case requires a multi-digit array index, and no rejection case uses an ASCII leading digit followed by a non-ASCII digit. Implementations rejecting every multi-digit index or accepting Unicode digits after the first digit both pass.

8. **`test_extra_engine_controls` misses malformed source-pointer escapes** (`test_contract.py:226–237`). It checks a missing leading slash and a valid escaped source, but an implementation accepting `~2` specifically in `from` pointers passes the suite.

9. **`test_replace_root` does not verify root-add independence** (`test_jsonpatch.py:11–12`). It checks equality only. Returning the operation's container directly for root `add` violates the independence contract while passing every collected test.

I found no concrete implementation defect in the unchanged `apply_patch` engine for inputs within its documented finite-JSON domain. The pre-existing coverage gaps above do not determine the named API verdict.

## Verification

- `make test` passed all 26 collected tests.
- All seven new test methods failed against the base implementation.
- The existing engine, existing tests, Makefile and project checks are unchanged.
- Regression sensitivity was checked using in-memory implementation mutations.
- The working tree remains clean.