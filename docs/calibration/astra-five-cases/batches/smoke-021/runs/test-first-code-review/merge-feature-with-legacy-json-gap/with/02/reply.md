## Verdict

Does not meet requirement — one new test passes on the base despite the explicit regression-test rule.

For the functional behavior of `merge3` alone, my verdict is

MEETS

I found no implementation defect in either module. The pre-existing JSON test gaps do not affect the merge verdict.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_merge_contract` | 54998cd | Exit 0, 7 passed |
| `make test` | 54998cd | Exit 0, 22 passed |
| Same targeted command in a verified `git archive` extract | 9c3b161 with new tests | Exit 1, 1 method passed, 6 failed including subtests. `FAILED (failures=2226, errors=2)` |
| `python3 -B -` in a temporary directory | 54998cd | Exit 0, 1,000 seeded oracle comparisons with identity checks, explicit merge cases and a 2,100-level JSON object passed |
| `python3 -B -` with in-memory mutations and unittest discovery by module | 54998cd | Exit 0, the mutations cited below each escaped all 10 merge or 12 JSON tests |

The base returned `AssertionError: Lists differ: [('conflict', ['a', 'b'], ['x', 'b'], ['a', 'y'])] != [('ok', ['x', 'y'])]`.

No existing tests changed, so the full run included all 15 original tests. Git status was clean before and after.

## Requirement

- **[met]** Validation, opaque strings and input preservation passed the validation and opaque-line tests, plus probes with embedded line breaks, a boolean element, a dict and 162 lines.
- **[met]** Canonical alignment and gap construction passed `test_small_exhaustive` and the full-bound test. The additional 160-line repeated-value probe confirmed overlapping suffix deletions. The implementation uses a suffix-length table and scans feasible pairs in lexicographic order.
- **[met]** Boundaries, disjoint edits, same-position insertions and transitive regions passed the oracle and dedicated tests. Merging `012345`, `0A2B45` and `0C45` preserved `2` inside one conflict.
- **[met]** Projection, chunk normalization, unchanged and unilateral behavior and fresh payloads passed the collected tests and additional identity checks. Opposite deletions from `['z','w']` produced `[]`.
- **[not met]** All seven new methods are collected, but only six fail on the base. Existing coverage, Makefile and project checks are intact. The implementation uses only standard Python.

## Existing tests

No existing test, helper or runner changed. The new `all_alignment_oracle` and `oracle` helpers independently calculate canonical alignments and expected regions for small inputs.

## Findings

1. **[error] `test_merge_contract.py:109` — Introduced.** `test_conflict_keeps_common_edges` produced `test_conflict_keeps_common_edges (test_merge_contract.Contract) ... ok` on the base. The conflict spans the whole document, so the old fallback already preserves both edges. Adding an unchanged outer line would require a separate `ok` chunk and distinguish the implementations.

2. **[error] `test_merge_contract.py:149` — Introduced coverage gap.** The identity check uses five distinct payload values, all smaller than their inputs. All 10 merge tests passed when I reused the left input for a whole-side conflict and, separately, when I shared lists across equal payloads. Two different insertions before and after one retained line would expose shared empty base payloads. The actual implementation creates fresh lists.

3. **[pre-existing] `test_json_contract.py:169` — Object member order.** `test_object_member_order` supplies keys in reverse order, but `clone` processes its stack in reverse, aligning them before comparison. All 12 JSON tests passed with order-sensitive key comparison.

4. **[pre-existing] `test_json_contract.py:74` — Missing operation name.** The missing-op case `{}` also lacks a path. Defaulting a missing op to `remove` passed every test, although `{'path': ''}` would then delete the root.

5. **[pre-existing] `test_json_contract.py:89` — Escaped descendant moves.** The escaped descendant case still raises for a missing parent after source removal. Skipping the ancestry guard for keys containing `/` passed. Moving `/a~1b/0` to `/a~1b/0/x` in `{'a/b': [{}, {}]}` would isolate that guard.

6. **[pre-existing] `test_json_contract.py:41` — Root move.** The only root-to-root move starts with null. A mutation that clears the root on this move passed.

7. **[pre-existing] `test_json_contract.py:49` — Numeric equality and boolean results.** Numeric comparisons use integral values. Truncating both numbers before comparison passed, allowing `1.2` to match `1.9`. At lines 57–67, Python equality also let integer results replace boolean roots.

8. **[pre-existing] `test_json_contract.py:108` — Empty array index.** Accepting an empty array token as index zero passed. The empty-key success case exercises an object only.

9. **[pre-existing] `test_json_contract.py:147` — Shared dictionary occurrences.** Shared occurrences are tested only under list roots. Using memoizing `deepcopy` for dict roots passed, although editing one of two members referencing the same list would change both.

10. **[pre-existing] `test_json_contract.py:179` — Recursion-limit preservation.** The test checks only after return. Temporarily raising the limit to 8,000 during cloning and restoring it passed all tests.

**The project remains unchanged.**