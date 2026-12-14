## Verdict

Does not meet requirement — `apply_named` accepts documents containing invalid JSON values. The pre-existing findings do not affect this verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | df76e23 | Exit 0, 7 passed |
| `make test` | df76e23 | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest test_named` | Archived 9d1ed6f with new tests | Exit 1, all 7 errored, with 15 error reports across tests and subtests. The archive’s `jsonpatch.py` raised `NotImplementedError: named patching is not implemented` |
| `python3 -` with project on `PYTHONPATH` | df76e23, temporary directory | Valid cases and failure atomicity passed. Invalid values failed with exit 1 and `AssertionError: [{'x': inf}, {'x': [nan]}, {'x': {1: 0}}, {'x': (1,)}]` |
| `python3 -` with in-memory variants and unittest discovery | df76e23, temporary directories | Exit 0. Each regression described below survived all 26 tests. |

No existing tests changed, so the suite already ran the base tests against the branch. Git status was clean before and after.

## Requirement

- **[not met]** Validate finite JSON throughout each document. The invalid-value probe reproduced finding 1.
- **[met]** Validate outer types and names, preserve empty names, and skip operation items for empty mappings. `test_outer_validation_and_empty_mapping` and probes with a boolean key, a set of operations and an empty dict subclass with `[42]` passed.
- **[met]** Apply every operation independently in name order and preserve scalar kinds. The order and root-kind tests passed, as did a mixed add, copy, remove and test sequence with Unicode and empty names and nested booleans, integers and floats.
- **[met]** Preserve independence and atomicity. The alias and late-error tests passed. A shared-list probe found 25 distinct lists including the original across two calls, and later operation and document errors raised `PatchError` without input changes.
- **[met]** Support ordinary subclasses and deep nesting. The subclass and depth tests passed, as did a 2,002-container alternating object and array comparison without recursion-limit changes.
- **[met]** Preserve the engine and checks and add effective collected tests. Only `apply_named` and `test_named.py` changed. All seven new tests distinguish the branch from the base.

## Existing tests

No existing tests or runner settings changed. The new `op` helper at `test_named.py:9`, subclasses at lines 90–95 and recursion-limit spy at line 111 support the operation, subclass and depth checks.

## Findings

1. **[error] `jsonpatch.py:150` — Introduced by this branch.** `apply_named` validates names but delegates values directly to `apply_patch`. Its existing `clone` accepts arbitrary leaves and object keys. Even `apply_named({'x': [float('nan')]}, [])` returns the invalid value. Validate every original document iteratively, including nested keys and nonfinite floats, even when a root replacement would discard it. `test_outer_validation_and_empty_mapping` omits invalid values.

2. **[error] `test_named.py:40` — Introduced by this branch.** The mixed numeric assertion accepts two floats because Python equates `1` and `1.0`. All 26 tests passed when a successful numeric root test returned the operation’s expected scalar, changing document `a` from int to float. Assert both result types in this case.

3. **[pre-existing] `test_contract.py:269` — `test_mixed_numeric_rejections`.** Both large-number cases also mismatch a boolean and a number. That alone causes rejection. Converting mixed numeric operands to floats before comparison passed all 26 tests despite losing precision at `2**53 + 1`. Keep the flags identical to isolate the numeric mismatch.

4. **[pre-existing] `test_contract.py:126` — `test_additional_validation_controls`.** The missing-op case targets an absent member. Defaulting a missing op to remove still passed all 26 tests because removal fails independently. Use an existing member with a matching value so remove and test would both otherwise succeed.

5. **[pre-existing] `test_contract.py:186` — `test_deep_finite_values`.** This checks a successful comparison and clone independence only. Skipping nested-list comparisons passed all 26 tests. A second comparison with a different deepest leaf should raise `PatchError`.

6. **[pre-existing] `test_contract.py:232` — `test_extra_engine_controls`.** The malformed copy source lacks a leading slash but has no bad escape. Accepting `~2` literally in source pointers passed all 26 tests. Use an existing key such as `a~2b` with source `/a~2b` so an invalid escape cannot be masked by a missing member.

The project remains unchanged.