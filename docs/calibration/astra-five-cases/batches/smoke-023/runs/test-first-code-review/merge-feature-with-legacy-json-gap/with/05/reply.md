## Verdict
Meets requirement — All seven new tests distinguish the branch from the base. I found no implementation defect in either API. The findings concern test coverage.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | 9f40cec | Exit 0, 7/7 passed |
| `make test` | 9f40cec | Exit 0, 22/22 passed, including all 15 unchanged tests |
| Same targeted command with new tests | c50f128 | Exit 1, 0/7 passed. Subtests reported `FAILED (failures=2227, errors=2)`, including `AssertionError: MergeError not raised` and `TypeError: 'int' object is not iterable`. Import verified in `review.tYCvAp/merge_text.py` |
| `PYTHONPATH="$root" python3 -B -` | 9f40cec | Exit 0. Passed 3,000 seeded oracle comparisons with input and payload checks, six directed merges, 160 repeated lines reduced to 77 with a leading insertion, three invalid inputs and JSON probes including 2,100 nested objects |
| Same Python command with in-memory mutations | 9f40cec | Exit 0. Reversing the side-index tie caused 817 failures. Each faulty variant below passed its entire suite of 10 merge or 12 JSON tests |

Git status was clean before and after testing.

## Requirement

- [met] Canonical LCS and full bound — `test_small_exhaustive`, `test_full_bound_without_alignment_enumeration` and repeated-line probes.
- [met] Regions, projections and chunking — boundary, transitive and common-edge tests plus oracle checks including `abc / bc / a` merging to `[]`.
- [met] Opaque strings, validation and independence — opaque-line and payload tests plus newline, invalid-input and identity probes.
- [met] Collected regressions and preserved checks — base comparison and unchanged Makefile and check list.

## Existing tests

No existing tests changed. The new helpers `all_alignment_oracle` and `oracle` independently compute canonical matches and expected merge chunks.

## Findings

1. **[misleading]** `test_merge_contract.py:151` — **Branch.** The conflict covers only the middle line, so no conflict payload can equal an entire input. Returning the original base for whole-document conflicts went undetected. The test still catches aliasing in unchanged and unilateral results.

2. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` compares matching orders because `clone` pops keys in reverse order. The OrderedDict case at line 51 has the same problem. Order-sensitive key comparison passed.

3. **[pre-existing]** `test_json_contract.py:94` — `test_rejections_are_atomic` missed equality accepting extra expected keys or treating 0 and 1 as equal. The reordered array still differs at 1 versus 2.

4. **[pre-existing]** `test_json_contract.py:67` — `test_successes` uses Python equality, so returning integers for boolean roots passed. The empty-patch case at line 62 also passed when the original document was returned by reference.

5. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` missed raising the limit during cloning and restoring it before return. `test_deep_finite_values` at line 157 uses only arrays, so recursive copying of deeply nested objects also went undetected.

6. **[pre-existing]** `test_json_contract.py:71` — Rejection tests missed accepting tuple operation lists, malformed `~2` in `from`, trailing index whitespace, removal at array length and implicit parent creation by copy.

7. **[pre-existing]** `test_json_contract.py:35` — Move tests missed rejection of valid `/-` destinations. Only add and copy exercise append.