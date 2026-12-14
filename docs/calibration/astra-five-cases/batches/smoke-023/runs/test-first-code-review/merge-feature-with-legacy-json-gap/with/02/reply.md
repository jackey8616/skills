## Verdict
Meets requirement — the new merge behavior and regressions passed review. The findings concern unchanged JSON tests. I found no implementation defect in either module.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_merge_contract` | 78e5e95 | 7 passed, exit 0 |
| `make test` | 78e5e95 | 22 passed, exit 0 |
| Same focused command with new tests in a verified base extract | d8c015b | All 7 methods failed, exit 1. `FAILED (failures=2227, errors=2)` includes subtests. `AssertionError: MergeError not raised` |
| `python3 -B -` in a temporary directory | 78e5e95 | 1,500 seeded oracle comparisons plus targeted probes passed, exit 0. My first 160-line expectation failed with `AssertionError`. Both sides delete the last line, so I corrected the expected conflict and reran. |
| `python3 -B -` with in-memory JSON mutations | 78e5e95 | All 12 JSON tests passed for each defect listed below. Control scripts exited 0. |

No existing test file changed. The full run included all 15 original tests. Git status was clean before and after.

## Requirement

- [met] Validation, opaque lines and input preservation passed the validation and opaque-line tests plus probes with bytes, 162 lines, embedded returns and NULs.
- [met] Canonical LCS ties and gap edits passed the exhaustive and full-bound tests plus the 160-line overlapping deletion probe. The standard-library implementation uses suffix lengths to select the earliest feasible pair.
- [met] Independent edits, boundary and same-position insertions, transitive regions and conflict projections passed the boundary, conflict and exhaustive tests plus seeded comparisons and a three-edit conflict on `pabcdefq`.
- [met] Fresh payloads, coalescing, empty results and unchanged or unilateral edits passed the independence and exhaustive tests plus identity checks and disjoint deletions of `wxyz` to empty.
- [met] All seven new methods failed on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing tests were edited. The new helpers `all_alignment_oracle` and `oracle` at `test_merge_contract.py:8` and `:19` independently check tie selection, regions and chunks.

## Findings

1. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` passes with order-sensitive comparison. The LIFO clone reverses the document’s keys to match the expected order before comparison. Testing both expected orders would expose this.

2. **[pre-existing]** `test_json_contract.py:94` — `test_rejections_are_atomic` misses unequal object values of the same type. Skipping comparison for every same-type member passed, allowing `{"x":1}` to match `{"x":2}`.

3. **[pre-existing]** `test_json_contract.py:89` — The escaped-key and root descendant moves still raise after removing the source because the destination parent disappears. Checking ancestry only for numeric first tokens passed. With `{"a/b":[{},{}]}`, that mutation would wrongly allow moving `/a~1b/0` to `/a~1b/0/x` because the second object shifts into position.

4. **[pre-existing]** `test_json_contract.py:87` — Interpreting integer `from: 1` as `/1` still fails on the empty object. A document with key `"1"` would expose the invalid coercion.

5. **[pre-existing]** `test_json_contract.py:108` — Invalid index spellings are tested only for insertion. Accepting leading zeros on reads and removals passed, allowing `remove /01` to delete the second element.

6. **[pre-existing]** `test_json_contract.py:62` — The empty-operation case checks equality only. Returning the original document for every empty patch passed, leaving the caller’s list exposed to result mutations.

7. **[pre-existing]** `test_json_contract.py:147` — `test_shared_input_occurrences` uses only list roots. Using alias-preserving `deepcopy` for object roots passed, so editing one of two keys sharing a list could change both.

8. **[pre-existing]** `test_json_contract.py:157` — `test_deep_finite_values` compares only equal deep values. Skipping comparison at nested singleton arrays passed, allowing a different deepest leaf to go undetected.

9. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only after calls return. Raising the process limit to 5,000 during cloning and restoring it passed despite the contract forbidding any change.

10. **[pre-existing]** `test_json_contract.py:67` — `test_successes` uses Python equality for boolean results. Returning integers 1 and 0 for true and false passed despite changing the JSON kind.