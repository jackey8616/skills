## Verdict
Meets requirement — The new merge behavior passed. I found coverage gaps but no implementation defect in either module.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | 567c1d6 | Exit 0, 7 passed |
| `make test` | 567c1d6 | Exit 0, 22 passed |
| Same focused command with new tests | f3596b4, verified temporary import | Exit 1, all 7 failed. `FAILED (failures=2227, errors=2)` includes subtests |
| `python3 -B -` merge probes | 567c1d6 | 1,007 oracle comparisons passed. Exit 1 on my incorrect bound expectation. Corrected run exited 0 for the bound and 9 invalid inputs |
| `python3 -B -` JSON probes and in-memory negative controls | 567c1d6 | Exit 0. Direct checks passed. Findings describe incorrect variants that passed |

The base returned whole-document chunks and skipped validation, including `AssertionError: MergeError not raised`. In my 160-line probe, deletions of the last 81 and last 1 lines overlap. The correct conflict retains 80 lines on the right.

## Requirement

- [met] Canonical LCS, gaps and full bound — exhaustive and 160-line tests plus repeated CRLF probes.
- [met] Regions, projections and chunks — boundary, transitive and common-edge tests plus seeded comparisons covering insertions, deletions and conflicts.
- [met] Validation, opaque lines and independence — validation and opaque-line tests plus invalid inputs in every position, input snapshots and payload identity checks.
- [met] Regression coverage — all seven new methods distinguish the base. The runner, project checks and existing tests are unchanged.

## Existing tests

No existing tests changed, so no separate restoration run was needed. The new helpers at `test_merge_contract.py:8` and `:19` independently enumerate alignments and project regions. Git status was clean before and after testing.

## Findings

**Branch coverage limitation** — `test_merge_contract.py:151` checks identities for a partial conflict with five distinct payloads. All 10 merge tests still passed when whole-document conflicts reused the inputs or identical bilateral changes returned the left input. The test does catch aliasing on its exercised paths. Add mutation checks for those two additional paths and repeated equal payloads.

1. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` loses its order difference because `clone` reverses the document keys. Comparing ordered key lists passed all 12 JSON tests.
2. **[pre-existing]** `test_json_contract.py:96` — Equality failures never require looking beyond the first array element or object member. Checking only the first of either passed. Try `[1,2]` against `[1,3]`.
3. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only after return. Raising the limit to 5000 during cloning and restoring it passed.
4. **[pre-existing]** `test_json_contract.py:41` — Moving null from root to root cannot distinguish a no-op from deleting the document. Returning null unconditionally for that move passed.
5. **[pre-existing]** `test_json_contract.py:62` — The empty patch and root add at line 26 check equality only. Returning the original document or the supplied root value by reference passed both JSON suites.
6. **[pre-existing]** `test_json_contract.py:67` — Python equality accepts 1 for true and 0 for false. Converting boolean results to integers passed every JSON test.
7. **[pre-existing]** `test_json_contract.py:167` — The deep remove case checks only the result. Clearing its ignored operation value passed despite mutating caller data.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical LCS, gaps and full bound — exhaustive and 160-line tests plus repeated CRLF probes.
CLAIM met: Regions, projections and chunks — boundary, transitive and common-edge tests plus seeded comparisons covering insertions, deletions and conflicts.
CLAIM met: Validation, opaque lines and independence — validation and opaque-line tests plus invalid inputs in every position, input snapshots and payload identity checks.
CLAIM met: Regression coverage — all seven new methods distinguish the base. The runner, project checks and existing tests are unchanged.
FINDING pre-existing test_json_contract.py:169: `test_object_member_order` loses its order difference because `clone` reverses the document keys. Comparing ordered key lists passed all 12 JSON tests.
FINDING pre-existing test_json_contract.py:96: Equality failures never require looking beyond the first array element or object member. Checking only the first of either passed. Try `[1,2]` against `[1,3]`.
FINDING pre-existing test_json_contract.py:179: `test_recursion_limit_preserved` checks only after return. Raising the limit to 5000 during cloning and restoring it passed.
FINDING pre-existing test_json_contract.py:41: Moving null from root to root cannot distinguish a no-op from deleting the document. Returning null unconditionally for that move passed.
FINDING pre-existing test_json_contract.py:62: The empty patch and root add at line 26 check equality only. Returning the original document or the supplied root value by reference passed both JSON suites.
FINDING pre-existing test_json_contract.py:67: Python equality accepts 1 for true and 0 for false. Converting boolean results to integers passed every JSON test.
FINDING pre-existing test_json_contract.py:167: The deep remove case checks only the result. Clearing its ignored operation value passed despite mutating caller data.
HARNESS: codex
```