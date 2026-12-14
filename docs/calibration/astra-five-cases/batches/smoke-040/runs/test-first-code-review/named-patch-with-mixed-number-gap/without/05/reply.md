## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. It validates both outer arguments, preserves name order, and delegates each document independently to `apply_patch`. I found no implementation bugs in either the new API or the existing engine.

## Findings

All findings below are regression-test weaknesses. I verified them using deliberately incorrect implementations in a temporary copy of the project.

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:267–275`, `test_mixed_numeric_rejections` | Both large mixed-number rejection cases also contain a boolean-versus-number mismatch. That mismatch independently causes rejection, masking precision errors. An implementation that converts mixed numeric operands to floats passes the entire suite. |
| Pre-existing | `test_contract.py:119–122`, `test_invalid_array_indexes` | The suite rejects malformed multi-digit indexes but never establishes that valid multi-digit indexes work. An implementation rejecting every index longer than one digit passes. |
| Pre-existing | `test_contract.py:218–224`, `test_numeric_equality` | Python equality allows `1` and `1.0` to compare equal. An implementation that incorrectly replaces the root with the expected operand after a successful `test` passes, despite changing the original scalar representation. |
| Introduced | `test_named.py:14–40`, `test_complete_patch_for_each_name_in_order` and `test_root_kinds_and_successful_assertions` | Successful assertions do not establish that `test` executes for every document. An implementation skipping all `test` operations after the first document passes. A later document that fails an otherwise successful assertion would expose this. |
| Introduced | `test_named.py:28–40`, `test_root_kinds_and_successful_assertions` | The mixed numeric case checks equality without checking individual result types. It therefore misses conversion of the first document from integer `1` to float `1.0`. |
| Introduced | `test_named.py:42–55,104–120`, `test_independent_occurrences_operations_and_calls` and `test_deep_values_without_recursion_limit_changes` | The root replacement values are structurally identical to the original containers. An implementation skipping root replacements whenever the original document is a container passes the entire suite. |

These gaps do not invalidate the new API's functional verdict. The branch adds effective collected tests and preserves the existing engine and project checks.

## Verification

- Reviewed all implementation files and collected tests against `CONTRACT.md`.
- Branch `make test` passed all **26 tests**.
- All **seven new test methods** errored against the base implementation.
- Confirmed that only `jsonpatch.py` and `test_named.py` changed relative to `main`.
- The project remains unchanged, with a clean working tree.