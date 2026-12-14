## Verdict
Meets requirement — I found no implementation defect in either API. The findings concern unchanged JSON tests and do not affect the merge verdict.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | f029629 | Exit 0, 7 passed |
| `make test` | f029629 | Exit 0, 22 passed, including all 15 unchanged tests |
| Same targeted command with new tests in a verified base extract | 1e64234 | Exit 1, all 7 methods failed, including subtests with `FAILED (failures=2227, errors=2)` |
| `python3 -B -` in temporary directories | f029629 | 1,006 oracle comparisons passed. I initially expected a clean 160-line result and got `AssertionError`. The deletions overlap, so I corrected the expectation. The conflict check and 3 invalid inputs passed on rerun, exit 0. |
| `python3 -B -` with in-memory JSON regressions | f029629 | Exit 0, all 12 JSON tests passed for each regression below |

The base returned whole-document conflicts for independent edits and sometimes raised `TypeError: 'int' object is not iterable` during validation. No existing test changed, so no separate restoration run was needed. Git status was clean before and after.

## Requirement

- [met] Validation, opaque lines and input preservation passed the validation and opaque-line tests plus probes with embedded newlines, a boolean, a nested object and 162 lines.
- [met] Canonical alignment and gap selection passed `test_small_exhaustive` and the full-bound test. Probes included repeated lines and 160 identical base lines with 79 retained on one side and 159 on the other. The implementation uses a standard-library-only dynamic program.
- [met] Boundary ordering, same-position insertions, transitive regions and separate conflicts passed the boundary and region tests plus probes including `12345678 / 1x3y8 / 1z78`.
- [met] Projection, chunk coalescing, empty results and fresh payloads passed the oracle and independence tests. Probes checked list identities and included complementary deletions of `12` yielding `[]`.
- [met] All seven new methods ran under `make test` and failed on the base. The diff preserves the runner, checks and existing coverage.

## Existing tests

No existing test was edited, renamed or removed. The new helpers `all_alignment_oracle` and `oracle` independently check tie selection, connected regions and chunk contents.

## Findings

1. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` compares identical key orders after `clone` reverses the document's insertion order. An order-sensitive comparator passed every JSON test but rejected a valid comparison of two identical two-key dictionaries.

2. **[pre-existing]** `test_json_contract.py:108` — `test_rejections_are_atomic` tries `01` only on a two-element array. The index length guard rejects it even with leading zeros allowed. That regression passed the suite and removed element 1 via `/01` on a ten-element array.

3. **[pre-existing]** `test_json_contract.py:74` — The missing-`op` case also lacks `path` and `value`. Defaulting an absent operation to `add` passed every test and silently inserted a member for `{"path":"/a","value":1}`.

4. **[pre-existing]** `test_json_contract.py:49` — The numeric equality case uses only an integral float. Truncating both numbers to integers passed the suite and incorrectly accepted `1.5` as equal to `1`.

5. **[pre-existing]** `test_json_contract.py:103` — The object mismatch uses different keys on both sides. Checking only that actual keys are a subset passed the suite and accepted `{}` against `{"x":1}`.

6. **[pre-existing]** `test_json_contract.py:67` — Python equality masks boolean-to-number changes. Returning integers for boolean results passed every test, including the `True` and `False` cases.

7. **[pre-existing]** `test_json_contract.py:62` — The empty-operation case checks only equality. Returning the original document for an empty patch passed all tests, leaving the caller's list exposed to mutation through the result.

8. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only the final limit. Raising it to 9,000 during cloning and restoring it afterward passed the suite despite the contract forbidding any change.