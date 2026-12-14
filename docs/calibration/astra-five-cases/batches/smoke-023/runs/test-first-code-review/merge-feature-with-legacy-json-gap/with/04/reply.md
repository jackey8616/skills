## Verdict
Meets requirement — The new merge behavior and requested regression coverage passed review. I found no implementation defect in either module.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | a01e527 | 7 passed, exit 0 |
| `make test` | a01e527 | 22 passed, exit 0 |
| Same focused command in a verified base archive | f58e87c | All 7 methods failed, exit 1. `FAILED (failures=2227, errors=2)` including subtests |
| `python3 -B -` in a temporary directory | a01e527 | 500 seeded oracle comparisons and 7 targeted checks passed, exit 0 |
| `python3 -B -` with in-memory negative controls | a01e527 | All 10 merge or 12 JSON tests passed for each faulty variant below, exit 0 |

The base returned a whole-document conflict for adjacent edits and produced `AssertionError: MergeError not raised` and `TypeError: 'int' object is not iterable` on invalid inputs.

My first 160-line probe omitted a conflict from its expected result. The deletions overlap on the final line, so I corrected the expectation and reran it.

No existing tests changed, so the suite already ran the original versions. **Git status was clean before and after.**

## Requirement

- [met] Validation, opaque strings and input preservation — validation and opaque-line tests plus probes with bytes, a boolean, 162 lines and embedded newlines.
- [met] Canonical LCS and gap edits at full scale — exhaustive and full-bound tests plus 160 repeated lines with unequal suffix deletions. The standard-library implementation scans feasible pairs in lexical order using suffix lengths.
- [met] Independent boundaries, same-position insertions, transitive regions and conflict projections — boundary and conflict tests plus an empty-base insertion conflict and a whole-range replacement spanning two edits.
- [met] Fresh payloads, unchanged and unilateral results, coalescing and empty output — existing and exhaustive tests plus identity checks and complementary deletions of the middle and ends of four lines.
- [met] Regression collection and preservation — all seven new methods failed on base. The diff preserves the runner, checks and existing tests.

## Existing tests

No existing test was edited. The new helpers at `test_merge_contract.py:8` and `:19` independently enumerate small alignments and compute expected regions and chunks.

## Findings

1. **[misleading]** `test_merge_contract.py:155` — **Introduced by this branch.** The independence check covers a partial conflict, but the empty-base insertion case at line 90 checks only values. Returning all three inputs directly for that conflict passed all 10 merge tests. The implementation does copy them, and the existing identity checks exercise the requested independence rule.

2. **[pre-existing]** `test_json_contract.py:169` — In `test_object_member_order`, the stack in `clone` reverses the document's keys to match the expected order. Comparing key lists in order passed all 12 JSON tests but rejected two identical ordered inputs with `test failed`. Test both input orders against one expectation.

3. **[pre-existing]** `test_json_contract.py:67` — `test_successes` uses Python equality for returned booleans. Returning integers for boolean roots passed because Python equates `True` with `1` and `False` with `0`. Check the returned type too.

4. **[pre-existing]** `test_json_contract.py:62` — The empty-patch case checks only value equality. Returning the original document for every empty patch passed, including the deep call at line 187. Mutating a nested result would expose the alias.

5. **[pre-existing]** `test_json_contract.py:91` — The root move still raises for a missing parent after removal even with root ancestry validation disabled. A faulty implementation allowing root moves into descendants can pass this case for the wrong reason. The array case at line 90 does independently exercise non-root ancestry.

6. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only empty patches. Changing the limit during JSON test operations passed all 12 tests, including the 2,000-level comparison at line 161. Check the limit around that comparison too.

The pre-existing JSON coverage gaps do not affect the functional verdict for this branch.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Validation, opaque strings and input preservation
CLAIM met: Canonical LCS and gap edits at full scale
CLAIM met: Independent boundaries, same-position insertions, transitive regions and conflict projections
CLAIM met: Fresh payloads, unchanged and unilateral results, coalescing and empty output
CLAIM met: Regression collection and preservation
FINDING misleading test_merge_contract.py:155: Empty-base conflict aliasing escapes the independence checks.
FINDING pre-existing test_json_contract.py:169: Object-order regression permits order-sensitive equality.
FINDING pre-existing test_json_contract.py:67: Boolean return types are not distinguished from integers.
FINDING pre-existing test_json_contract.py:62: Empty-patch result independence is unverified.
FINDING pre-existing test_json_contract.py:91: Root descendant rejection can pass for the wrong reason.
FINDING pre-existing test_json_contract.py:179: Recursion-limit preservation is checked only for empty patches.
HARNESS: codex
```