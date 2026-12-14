## Verdict

Meets requirement — I found no implementation defect in the summary API or supplied engines. The new tests catch the missing API on the base. The coverage gaps below are separate from functional correctness.

MEETS

## Findings

1. **[misleading]** `test_summary.py:100` — **Introduced here.** `test_deep_values_and_full_transaction_bounds` uses 40 empty patches. All 17 tests passed when the API rejected 30 operations, and separately when it validated the full history but summarized only the first operation of each successful patch. Make operation 30 change the expected counts.

2. **[misleading]** `test_summary.py:51` — **Introduced here.** The conflict test only distinguishes zero from one. Only root rows get strict integer checks at line 48. All 17 tests passed with counts capped at one or with boolean conflict fields on transaction rows. Assert two conflicts on one merge and check field types on every row.

3. **[pre-existing]** `test_contract.py:131` — The shared-value test checks identities without verifying that either occurrence survived. Returning empty arrays for all three versions passed. The same test never inspects the root removal before overwriting it at line 148, and never asserts the root conflict for `(False, 0, True)`. Ignoring root removal or dropping boolean-base conflicts passed.

4. **[pre-existing]** `test_contract.py:172` — `test_errors_and_atomicity` accepts any nonempty message. Replacing the original patch diagnostic with `HistoryError('failure') from None` passed despite losing both required alternatives.

5. **[pre-existing]** `test_contract.py:184` — Converting the reversed transactions to plain `list` drops the outer subclass. All nine original tests passed when `build_merged_history` rejected list subclasses. The new summary subclass test now catches this indirectly.

6. **[pre-existing]** `jsonpatch.py:117` — No collected test directly exercises `apply_patch`. Treating move as copy, skipping pointer decoding, accepting noncanonical numeric indexes, equating booleans with numbers in patch tests, or dropping operations-list validation each left all 17 tests green.

7. **[pre-existing]** `jsonmerge.py:74` — Disabling either one-sided merge rule independently passed all 17 tests. So did choosing left for an array-base conflict, omitting tilde escaping, returning integer snapshot presence flags, or adding an extra top-level result field. Direct merge assertions would catch these changes.

8. **[pre-existing]** `test_history.py:6` — The fork tests only exercise an empty list and `None`. Rejecting every nonempty history in `build_history` passed all 17 tests.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `1d632bd` | Exit 0, 8 passed |
| `make test` | `1d632bd` | Exit 0, 17 passed |
| `python3 -B -m unittest -v test_summary` | Archived `2884c85` with new tests | Exit 1, all 8 errored, 13 errors including subtests. Verified import from the archive. |
| `python3 -B -` in temporary directories | `1d632bd` | Exit 0, summary, validation, bounds, patch, merge and fork probes passed |
| `python3 -B -` with in-memory negative controls | `1d632bd` | The regressions listed above survived the indicated suites |

Base failure excerpt

```text
NotImplementedError: history summary is not implemented
FAILED (errors=13)
```

No existing test changed, so the full suite ran the original tests against the branch. Git status was clean before and after.

## Requirement

- **[met]** Canonical order, final values and local prepatch conflicts — readiness and conflict tests plus a two-conflict merge followed by remove, copy and a child.
- **[met]** Exact fields, integer counts, occurrence depth and freshness — nested, shared and independence tests plus repeated calls with shared mixed arrays, empty objects and empty histories.
- **[met]** Subclasses, bounds and recursion limit — depth and subclass tests plus 40 merges with 30 operations each and a 2,000-level object.
- **[met]** Validation, atomic failure and input preservation — error tests plus invalid bounds, mixed dependencies, a cycle and a late invalid index. Successful calls also preserved shared inputs.
- **[met]** Effective collected tests and preserved project files — all eight tests failed on the base. The diff only replaces the summary stub and adds its test module.

## Existing tests

No existing test or runner changed. New helpers `op`, `patch`, `merge` and `row` construct inputs and expected records. The recursion-limit spy checks the process constraint.

**The project remains unchanged.**