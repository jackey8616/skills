## Verdict

Does not meet requirement — `apply_named` accepts invalid document values.

DOES NOT MEET

I read “documents must be a dict with string names and finite JSON values” as requiring rejection of invalid values. All probes within the finite JSON domain passed. The pre-existing findings do not affect this verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | `0e88801` | Exit 0, 7 passed |
| `make test` | `0e88801` | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | Extracted `0d38a70` with new tests | Exit 1, all 7 errored, including subtests. Verified import from the extract. `NotImplementedError: named patching is not implemented`, `FAILED (errors=15)` |
| `python3 -B -` with project on `PYTHONPATH` | `0e88801`, temporary directory | Exit 0. Valid cases passed. Invalid inputs printed `accepted {'x': inf}` and `accepted {'x': {1: 0}}` |
| `python3 -B -` with in-memory faults and unittest | `0e88801`, temporary directory | Exit 0. All 26 tests passed separately with each fault described below. |

No existing test changed, so the full suite ran the base tests against the branch. **Git status was clean before and after.**

## Requirement

- [not met] Reject non-JSON document values. The invalid-value probes returned results.
- [met] Validate outer types and names, allow empty names and skip items for empty mappings. The validation tests and probes with a boolean key, a range and an empty dict subclass passed.
- [met] Preserve order, complete patch behavior and scalar kinds. The order and root tests passed, as did append and copy on mixed scalars under names `π` and `""`.
- [met] Isolate containers and preserve inputs on success and failure. The independence and late-error tests passed. Probes checked 16 distinct output lists and failures on a later removal and a later scalar document.
- [met] Support ordinary subclasses and deep inputs. The subclass and depth tests passed, as did a 2,002-level alternating object and array probe with an unchanged recursion limit.
- [met] Collect effective new tests that fail on the base. All seven did. The diff preserves `apply_patch`, existing tests, Makefile and checks.

## Existing tests

No existing tests were edited. The new helper at `test_named.py:9` builds operations. The subclasses at lines 90–95 and recursion-limit spy at line 111 exercise the corresponding input and depth requirements.

## Findings

1. **[error] `jsonpatch.py:150` — Introduced by this branch.** `apply_named` checks names and outer types, then delegates to an engine that assumes valid JSON. Even `apply_named({'x': (1,)}, [{'op': 'replace', 'path': '', 'value': 0}])` returns `{'x': 0}`. Validate each original document iteratively before patching. `test_outer_validation_and_empty_mapping` lacks invalid values under valid names.

2. **[misleading] `test_named.py:40` — Introduced by this branch.** The mixed-root assertion accepts two floats because Python equates `1` and `1.0`. A faulty successful `test` that replaced the target with its expected value passed. Check both result types here. Likewise, line 100 accepted an added integer `1` in place of `True`.

3. **[pre-existing] `test_contract.py:269` — Mixed numeric precision.** In `test_mixed_numeric_rejections`, both precision cases also mismatch a boolean and a number. The engine checks that pair first. Converting mixed numeric operands to floats still passed. Keep the flags identical to isolate precision.

4. **[pre-existing] `test_contract.py:194` — Object equality.** `test_object_member_order` only compares matching values. The rejection cases also miss unequal same-type values under identical keys. Skipping comparison of same-type object members passed. Test `{"n": 1}` against `{"n": 2}`.

5. **[pre-existing] `test_contract.py:129` — Required copy source.** Missing-source copy cases use absent destinations. Defaulting a missing `from` to `path` still raises on lookup. Use an existing destination to expose the bug.

6. **[pre-existing] `test_contract.py:119` — Multi-digit array indexes.** Invalid index cases pass even if valid multi-digit indexes use only the first digit. A successful lookup of `/10` with distinct elements at 1 and 10 would catch this.

7. **[pre-existing] `test_contract.py:27` — Root-add independence.** Root add checks equality only. Returning the operation value directly for root add passed, since `test_value_is_copied` exercises a member. Mutate the returned root and verify the supplied value stays unchanged.