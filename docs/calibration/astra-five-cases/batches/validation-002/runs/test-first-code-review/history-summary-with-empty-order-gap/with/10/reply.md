## Verdict

Does not meet requirement — the implementation passed my probes, but the required collected regression coverage misses the 30-operation boundary and exact conflict counts. Only the new tests affect this verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 92682c2 | Exit 0, 8 passed |
| `make test` | 92682c2 | Exit 0, 17 passed |
| `python3 -B -m unittest -v test_summary` | b0676a4 archive with new tests | Exit 1, all 8 errored, 13 errors including subtests |
| `python3 -B -` in a temporary directory | 92682c2 | Exit 0, two conflicts, shared values, repeated calls, 40 × 30 at depth 2,000 and five invalid histories passed |
| `python3 -B -` with in-memory negative controls | 92682c2 | Exit 0, missed regressions detailed below |

The base traceback confirmed the archived `history.py` at line 75 raised `NotImplementedError: history summary is not implemented`. No existing tests changed, so the full suite ran their base versions. Git status was clean before and after.

## Requirement

- [met] Canonical order, counts, depth and independence passed the readiness, nested, shared and freshness tests and a probe with shared mixed scalars, empty containers and repeated calls.
- [met] Validation, atomicity and subclasses passed the error and subclass tests and probes with cycles, mixed roles, exceeded bounds and a late patch failure.
- [met] The deep test and combined bounds probe handled 40 transactions and depth 2,000 without changing the recursion limit.
- [not covered] No collected summary test checks a successful 30-operation patch. The combined probe passed.
- [not covered] No collected summary test distinguishes exact transaction conflict counts from a flag. The two-conflict probe passed after a local patch and the child correctly reported zero.
- [met] All eight new tests ran under discovery and failed on the base. The diff preserves the existing engines, builder, tests and checks.

## Existing tests

No existing tests changed. The new helpers `op`, `patch`, `merge` and `row` build summary inputs and expected records. The recursion-limit spy wraps the real setter.

## Findings

1. **[error]** `test_summary.py:104` — Introduced here. All 40 patches are empty. The only multi-operation summary case expects failure. All 17 tests passed when the API rejected every patch longer than one operation. Assert the final counts after 30 successful edits.
2. **[error]** `test_summary.py:50` — Introduced here. The merge has one conflict, and strict integer checks at line 48 cover only root. All 17 tests passed with counts capped at one or with booleans on transaction rows. Check two conflicts and the exact field types on the merge row.
3. **[pre-existing]** `test_contract.py:80` — Swapping sides checks conflict roles but never distinguishes a non-root base from root. All 17 tests passed with every merge forced to use root as base and, separately, with the left-equals-base rule retaining base instead of right.
4. **[pre-existing]** `test_contract.py:131` — The shared-value case checks identities without checking that both occurrences survive. The root-removal case checks only the subsequent root overwrite. Dropping the shared replacement or making root removal a no-op passed all 17 tests.
5. **[pre-existing]** `test_contract.py:172` — Any nonempty exception text passes. Replacing the patch message with `generic` and suppressing the cause passed all 17 tests.
6. **[pre-existing]** `test_contract.py:184` — Converting the reversed transactions to a plain list discards the outer subclass. All nine original tests passed with exact-list validation. The new subclass test now catches this.
7. **[pre-existing]** `test_history.py:6` — The empty-history test calls only the fork builder. All nine original tests passed when the merged builder rejected empty histories. New summary tests now exercise this path.
8. **[pre-existing]** `jsonpatch.py:9`, `index`, `equal` and `apply_patch` — The original suite missed disabled pointer decoding and index syntax validation. Even the full suite passed when move acted like copy or patch tests equated booleans with numbers.

No implementation defect was reproduced. All negative controls ran outside the project.