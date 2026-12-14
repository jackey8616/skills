## Verdict

Meets requirement — the summary implementation passed the contract probes. I found test coverage gaps but no implementation defect in the branch or supplied engines.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 7d57958 | Exit 0, 8 passed |
| `make test` | 7d57958 | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | Extracted 37bac63 with new tests | Exit 1, all 8 errored, 13 errors including subtests. Imported the extracted history.py. `NotImplementedError: history summary is not implemented` |
| `python3 -B -` in a temporary directory | 7d57958 | Exit 0, all three probe groups passed |
| `python3 -B -` with in-memory changes and unittest | 7d57958 | Exit 0, regression controls detailed below |

No existing test file changed. Git status was clean before and after.

## Requirement

- [met] Canonical order, final values and local prepatch counts. The readiness and conflict tests passed, as did a two-conflict merge followed by root replacement, append and a child.
- [met] Exact fields, integer counts, occurrence depth and independence. The nested, shared and independence tests passed. I also checked repeated mixed values with empty leaves, with and without transactions, across calls.
- [met] Subclasses, bounds and recursion safety. The subclass and depth tests passed. I combined 40 transactions, 30 operations each and 2,000 nested objects with a recursion-limit spy.
- [met] Validation, atomic errors and input preservation. The error test passed. I also checked a cycle, both exceeded bounds and a late invalid move against input snapshots.
- [met] Effective collected regressions and preserved project checks. All eight new tests failed on the base. The diff changes only the stub and adds test_summary.py.

## Existing tests

No existing tests changed. Added `op`, `patch` and `merge` at `test_summary.py:8–18` construct patch and graph inputs. `row` at line 21 specifies expected records. The spy at line 105 checks recursion-limit calls.

## Findings

The following are gaps in otherwise useful tests. Each simulated regression passed all 17 tests unless indicated.

1. **[misleading]** `test_summary.py:100` — Introduced. `test_deep_values_and_full_transaction_bounds` gives all 40 transactions empty patches. Rejecting exactly 30 operations in the summary API passed. The existing 30-operation test calls the builder directly.
2. **[misleading]** `test_summary.py:50` — Introduced coverage gap. The conflict test only distinguishes zero from one. Capping counts at one passed, as did returning booleans for non-root conflict counts. Line 48 checks integer types only on root. Assert a two-conflict row and check types on every row.
3. **[pre-existing]** `test_contract.py:131` — The root removal result is overwritten by a root add before the asserted version. Making root removal a no-op passed. The same test never checks root conflict records or the contents of shared versions. Dropping root conflicts or reducing `[[], []]` transaction values to `[]` passed.
4. **[pre-existing]** `test_contract.py:80` — The merge scenarios never distinguish a named non-root base from root when it matters. Always using root as base passed, as did disabling the left-equals-base rule in `merge_documents`.
5. **[pre-existing]** `test_contract.py:152` — `test_errors_and_atomicity` checks only for a nonempty message. Replacing patch failures with `raise HistoryError('generic') from None` passed despite losing the required message and explicit cause.
6. **[pre-existing]** `test_contract.py:80` — The copy source is scalar. Removing the copy clone passed. No collected case exposed a move implemented as copy, disabled pointer decoding, permissive digit indexes or patch tests equating booleans with numbers (`jsonpatch.py:17,23,95,132–138`).
7. **[pre-existing]** `test_contract.py:105` — Snapshot dictionary equality accepts numeric presence flags. Returning `0` for absent members instead of `False` passed.
8. **[pre-existing]** `test_contract.py:184` — Converting the reversed transaction array to plain `list` loses the subclass. All nine old tests passed with an exact-list restriction. The new subclass test catches it.
9. **[pre-existing]** `test_history.py:6` — Both tests target the fork engine. Disabling its entire nonempty evaluation loop passed. The nine old tests also allowed the merged builder to reject empty histories. The new summary tests cover that case indirectly.