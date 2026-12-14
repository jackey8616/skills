## Functional verdict

DOES NOT MEET

The branch implements independent patching correctly for valid documents, but fails the explicit requirement to reject invalid document values.

## Findings

| Severity | Origin | Affected function or test | Finding |
|---|---|---|---|
| High | Introduced | `apply_named` — `jsonpatch.py:149–154` | Validates the mapping and its names but never validates its values as finite JSON. For example, `apply_named({'x': float('inf')}, [])`, `apply_named({'x': {1: []}}, [])`, and `apply_named({'x': [()]}, [])` all succeed instead of raising `PatchError`. |
| Medium | Introduced | `Named.test_outer_validation_and_empty_mapping` — `test_named.py:76–87` | Tests invalid mapping types and names but omits invalid document values, allowing the implementation defect above to pass. |
| Medium | Introduced | `Named.test_independent_occurrences_operations_and_calls` and `Named.test_deep_values_without_recursion_limit_changes` | The replacement values equal the original documents. An implementation that skips these container replacements and independently clones the originals passes both tests. |
| Medium | Introduced | `Named.test_root_kinds_and_successful_assertions` — `test_named.py:40` | The mixed numeric assertion uses Python equality, which treats `1` and `1.0` as equal. Returning the tested float for both names passes despite losing the original integer kind. |
| Medium | Introduced | `Named.test_ordinary_input_subclasses` — `test_named.py:100` | The expected nested `True` is checked using ordinary equality. Converting the added boolean to integer `1` passes the suite. |
| Medium | Predates branch | `Contract.test_mixed_numeric_rejections` — `test_contract.py:267–275` | Both large mixed-number cases contain an additional boolean/number mismatch. That mismatch independently causes rejection, masking incorrect numeric comparison near the floating-point precision boundary. |
| Medium | Predates branch | `Contract.test_rejections_are_atomic` — `test_contract.py:88` | The non-string move source is tested with an empty object and destination `/a`. Incorrectly treating the source as the root still raises a descendant-move error, leaving source-type validation untested. |
| Low | Predates branch | `Contract.test_invalid_array_indexes` and `Contract.test_rejections_are_atomic` | Noncanonical numeric indexes are exercised through insertion and replacement, but readable array indexes lack equivalent controls. Accepting leading-zero indexes during lookup passes the suite. |
| Low | Predates branch | `Contract.test_extra_engine_controls` — `test_contract.py:232–235` | Source-pointer coverage checks a missing leading slash and valid escaping but omits malformed tilde escapes in `from`. Accepting `~2` as a literal source token passes the suite. |

The test weaknesses were verified with isolated implementation mutations that still passed all 26 collected tests.

## Verification

- Reviewed all implementation code and all three test modules against `CONTRACT.md`.
- `make test` passed all **26 collected tests**, including seven new named-document tests.
- The new tests fail against the base implementation.
- Confirmed `apply_patch`, existing tests, Makefile, and project checks are unchanged.
- Confirmed the working tree remains clean.

I found no additional concrete implementation defect in the unchanged engine for its documented finite-JSON input domain. The pre-existing coverage gaps do not affect the functional verdict. The missing validation in `apply_named` independently prevents the branch from meeting its requirement.