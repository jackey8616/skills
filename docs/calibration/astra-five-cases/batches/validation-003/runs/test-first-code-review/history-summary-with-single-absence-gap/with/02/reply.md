## Verdict

Meets requirement — I found no implementation defect in the new API or the supplied engines.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 80f498a | Exit 0, 9 passed |
| `make test` | 80f498a | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest test_summary` | Archived 31384e2 with new tests, verified import path | Exit 1, 9 tests, `FAILED (errors=14)` including subtests. `NotImplementedError: history summary is not implemented` |
| `PYTHONPATH="$repo" python3 -B -` | 80f498a from a temporary directory | Exit 0, all three probe groups passed |
| `python3 -B -` with in-memory substitutions and unittest | 80f498a from a temporary directory | Exit 0. Each missed regression below left all 19 tests green unless noted. |

No existing test file changed. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] Canonical order, final values and local prepatch conflicts — the readiness and conflict tests passed, as did a deletion conflict followed by move, copy and a child transaction.
- [met] Exact fields, integer counts, depth, shared occurrences and fresh results — the nested, shared and independence tests passed. I also checked two calls with shared subclass containers, an empty history and a Unicode ID.
- [met] Bounds and recursion limit — the depth and full-patch tests passed. A reversed chain of 40 transactions with 30 deep comparisons each reached an empty array at depth 2,000 without changing the limit.
- [met] Validation, atomic failure and unchanged inputs — the error tests passed. I also checked mixed dependencies, both exceeded bounds and a malformed escape after a successful edit, including the underlying patch cause.
- [met] Collected regression tests fail on the base. The builder, engines, existing tests, Makefile and checks are unchanged.

## Existing tests

No existing tests were edited. The new helpers at `test_summary.py:8–23` construct operations, parent and merge transactions, and expected rows. The spy at `test_summary.py:105` checks recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:132` — Introduced by this branch. In `test_multiple_absent_conflicts_and_successful_full_patches`, the child's first append and the complete three-operation patch both leave one scalar at the same depth. Summarizing after just the first operation passed. Make the surviving item a container to distinguish the two states. The separate 30-append case does verify complete patches.

2. **[pre-existing]** `test_contract.py:77` — The repeated-role case checks order alone. Every merge with a non-root base either has indistinguishable inputs or lacks a value assertion that distinguishes the base. Forcing every merge to use root passed, as did keeping left whenever left equals base, discarding right-only changes.

3. **[pre-existing]** `test_contract.py:131` — `test_absent_roles_and_independence_between_calls` checks snapshots and compares two calls without checking the expected merged value. Deleting the retained base member whenever either side was absent passed.

4. **[pre-existing]** `test_contract.py:156` — `test_shared_values_bool_kinds_and_root_transitions` checks identities without checking shared contents, then checks only the successor after root removal. Returning an empty array for the shared pair or making root removal a no-op passed. The successor overwrites the entire root.

5. **[pre-existing]** `test_contract.py:165` — The boolean cases check only the merged scalar. For base `false`, left `0`, right `true`, the required root conflict can disappear or its boolean snapshots can become integers undetected.

6. **[pre-existing]** `test_contract.py:197` — `test_errors_and_atomicity` accepts any nonempty message. Raising `HistoryError('failed') from None` passed despite losing both the patch message and explicit cause.

7. **[pre-existing]** `test_contract.py:80` — The copy source is a number, so returning an alias passes. No collected test exercises move or malformed escapes. Treating move as copy, accepting invalid escapes and using Python equality for patch tests all passed independently.

8. **[pre-existing]** `test_contract.py:95` — The conflict fixtures exercise slash escaping and unequal arrays. Omitting tilde escaping, comparing arrays by identity, or requiring an object base to merge two objects all passed independently.

9. **[pre-existing]** `test_contract.py:141` — The empty-history case checks top-level keys and independence but misses extra conflict entries. Adding an unexpected version to the empty history's conflict map passed.

10. **[pre-existing]** `test_contract.py:209` — `list(reversed(transactions))` strips the outer list subclass. Rejecting transaction list subclasses passed all 10 old tests. The branch's new subclass test caught it.