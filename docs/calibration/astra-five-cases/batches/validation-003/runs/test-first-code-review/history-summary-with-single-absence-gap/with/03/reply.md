## Verdict

Meets requirement — I found no implementation defect in the new API or the supplied engines. The test gaps below survived controlled changes to the code in memory.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 3be46ff | Exit 0, 9 passed |
| `make test` | 3be46ff | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | Archived 183b807 with new tests | Exit 1, all 9 errored, with 14 errors counting subtests |
| `python3 -B -` in temporary directories | 3be46ff | Exit 0, independent summary, validation, ownership, bounds and named-base merge probes passed |
| `python3 -B -` with in-memory substitutions and unittest | 3be46ff | Exit 0, surviving controls detailed below |

The base traceback confirmed that the extracted `history.py:75` ran and raised `NotImplementedError: history summary is not implemented`.

No existing tests changed. Both `git status --porcelain` checks were clean.

## Requirement

- **[met]** Canonical order, final patches and local conflict counts passed the readiness and conflict tests. Probes covered Unicode IDs, a removed boolean/number conflict and disjoint edits against a non-root base.
- **[met]** Exact fields, integer counts, occurrence depth and independence passed the nested, shared and repeated-call tests. Probes reused an array containing a float and an empty object and checked distinct rows across calls with and without transactions.
- **[met]** Subclasses, limits and recursion safety passed the bounds and subclass tests. A combined probe used 40 transactions with 30 operations each and 2,000 nested objects at the original recursion limit.
- **[met]** Validation and atomicity passed the error tests. A failed move after removal, a cycle and both exceeded bounds raised `HistoryError` with inputs intact.
- **[met]** All nine collected tests fail on the base. The diff preserves the builder, engines, existing tests, Makefile and checks.

## Existing tests

No existing test changed. New helpers at `test_summary.py:8–23` construct operations, parent and merge entries and expected rows. The spy at line 105 checks recursion-limit changes. Lines 116–121 supply ordinary subclasses.

## Findings

1. **[misleading]** `test_summary.py:128` — **Introduced by this branch.** In `test_multiple_absent_conflicts_and_successful_full_patches`, appending twice and removing once gives the same summary as the first append alone. Truncating three-operation patches to one passed all 19 tests. The separate 30-operation case checks appends only.

2. **[misleading]** `test_summary.py:50` — **Introduced by this branch.** Both summary merge fixtures preserve the entire base before patching. All 19 tests passed when merge rows counted the locally patched base while retaining real conflict counts. A merge combining disjoint edits would distinguish these results. The suite also passed when the summary skipped floats (`test_summary.py:37`).

3. **[pre-existing]** `test_contract.py:59` — The readiness oracle verifies scheduling, but all generated values are null. Always using root as the merge base passed all 19 tests. So did selecting base instead of right when left equals base.

4. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots and compares two calls without asserting the expected merged value. Dropping a retained base member when either side deleted it passed all 19 tests.

5. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without checking contents. Replacing shared-array versions with empty arrays passed the 10 old tests. The root transition checks only the subsequent overwrite, so making root removal a no-op passed all 19. Dropping scalar conflicts or emitting `/` for the root conflict also passed.

6. **[pre-existing]** `test_contract.py:141` — The empty-conflict test checks independence without verifying the unchanged child values. Replacing child values equal to `{'x': []}` with `{}` passed all 19 tests.

7. **[pre-existing]** `test_contract.py:197` — A nonempty error string proves neither message preservation nor exception chaining. Raising a generic `HistoryError` with no explicit cause passed all 19 tests.

8. **[pre-existing]** `test_contract.py:209` — Converting the reversed transactions to a plain list loses the outer subclass. Rejecting list subclasses there passed all 10 old tests. The new subclass test catches it.

9. **[pre-existing]** `jsonpatch.py:117` — Collected patch cases let move behave like copy, pointers skip decoding, array indexes accept leading zeros and patch tests equate booleans with numbers. Each substitution passed all 19 tests. Likewise, `test_contract.py:95` checks slash escaping but omitting tilde escaping in merge paths passed.

These are demonstrated regression-coverage weaknesses. The pre-existing findings do not change the functional verdict for `history_summary`. The project remains unchanged.