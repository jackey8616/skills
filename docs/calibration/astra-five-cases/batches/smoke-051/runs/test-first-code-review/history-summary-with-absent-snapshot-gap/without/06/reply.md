## Functional verdict

MEETS

The branch correctly implements `history_summary` at `history.py:74–93`. It preserves the existing history engine, counts JSON occurrences iteratively, and returns independent summaries with prepatch conflict counts. I found no concrete implementation bugs in the new API or the unchanged engines.

## Findings

The following are regression-test weaknesses. I verified the principal gaps by running intentionally incorrect implementations in memory.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises one conflict. An implementation that caps every conflict count at one passes the entire suite. |
| `test_summary.py:43–48` — `test_nested_occurrences_and_empty_containers` | Checks integer types only for root summaries. Returning boolean conflict counts for every transaction passes because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:100–113` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. No successful summary test requires multiple operations in one transaction. An implementation rejecting every patch longer than one operation passes all 17 tests. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:148–151` — `test_shared_values_bool_kinds_and_root_transitions` | Never checks the intermediate version after root removal. Making root removal a no-op passes because the subsequent root addition overwrites the evidence. |
| `test_contract.py:153–176` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Replacing the underlying patch error with a generic `HistoryError` and suppressing its cause passes, despite the contract requiring preservation of the message or cause. |
| `test_contract.py:178–187` — `test_full_bounds_subclasses_and_deep_merge` | Converts the transaction subclass back to a plain list before calling the engine. The original suite accepts an implementation rejecting transaction-list subclasses. The new summary tests indirectly close this gap. |
| `jsonpatch.apply_patch` — `jsonpatch.py:130–139` | No collected test exercises `move`. Treating every move as a copy passes the entire suite. Source removal, destination resolution after removal and descendant rejection are consequently unprotected. |
| `jsonpatch.equal` — `jsonpatch.py:90–114` | No collected patch test distinguishes booleans from numerically equal integers. Replacing JSON equality with Python equality passes the entire suite. |
| `jsonmerge.merge_documents` — `jsonmerge.py:83–84` | The suite does not require selection of the right value when left equals base and right differs. Disabling that decision entirely passes all tests. |
| `jsonmerge.snapshot` — `jsonmerge.py:66–67` | No collected test checks absent-member conflict snapshots. Representing absence as a present JSON null passes all tests, violating the merge contract. |

These pre-existing gaps do not change the functional verdict for the new API.

## Verification

- `make test` passed all **17 collected tests**.
- All **eight new summary tests** failed against the base implementation.
- Additional checks passed with 40 transactions, 30 operations each and 2,000-level nesting simultaneously, and with multiple conflicts followed by a multi-operation local patch.
- Compared against `main` (`0cbb972`). Only `history.py` and `test_summary.py` differ. The existing engines, tests, Makefile and project checks remain intact.
- The working tree remains clean.