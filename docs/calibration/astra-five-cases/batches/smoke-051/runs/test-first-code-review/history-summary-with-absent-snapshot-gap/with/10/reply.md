## Verdict

Meets requirement — I found no implementation defect in the summary or supplied engines. The new tests detect the missing API on base. Several narrower regressions still pass, as detailed below.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `e6b8c9d` | Exit 0, 8 passed |
| `make test` | `e6b8c9d` | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | `92dd4de`, verified archived import | Exit 1, 8 tests, 13 errors including subtests. `NotImplementedError: history summary is not implemented` |
| `python3 -B -` independent probes | `e6b8c9d` | Exit 0, all assertions passed |
| `python3 -B -` in-memory negative controls | `e6b8c9d` | Exit 0. The controls exposed the gaps below. |

## Requirement

- **[met]** Order, final values and local conflicts — readiness and conflict tests plus a two-conflict merge with a two-operation patch and an empty-ID child.
- **[met]** Exact rows, integer counts, depth and independence — nested, shared and freshness tests plus repeated calls with shared arrays containing objects, nulls and floats.
- **[met]** Subclasses and limits — subclass and deep tests plus 40 transactions of 30 operations on 2,000 nested objects with unchanged recursion limit.
- **[met]** Errors and input preservation — atomicity tests plus mixed dependencies and a late invalid move. Both raised `HistoryError` and preserved inputs.
- **[met]** Effective collected tests and intact project checks — all eight new tests errored on base. Only `history.py` and `test_summary.py` differ. Git status was clean before and after.

## Existing tests

No existing test or runner changed. The new helpers at `test_summary.py:8–23` construct patches, transactions, merges and expected rows. The spy at line 105 checks recursion-limit use.

## Findings

The following are demonstrated regression coverage gaps. The negative controls introduced deliberately incorrect behavior in memory without modifying the project.

### Introduced by this branch

1. **[misleading]** `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` uses 40 empty patches. Rejecting exactly 30 operations in the summary passed all 17 tests. The older 30-operation test calls only the builder.

2. **[misleading]** `test_summary.py:50` — The branch tests conflict timing and inheritance with just one conflict. Capping the count at one passed, as did returning boolean counts for transaction rows. Line 48 checks types only on root. At line 38 the deepest value is a string, so ignoring empty objects when computing depth also passed.

### Predating this branch

3. **[pre-existing]** `test_contract.py:132` — The shared-value case checks identities without checking contents. Dropping the shared array items passed. Line 150 checks only the replacement after root removal, so making root removal a no-op also passed.

4. **[pre-existing]** `test_contract.py:80` — The role test swaps left and right but always uses root as base. Forcing every merge to use root passed. So did dropping the left-equals-base rule and selecting base when both sides agree on a change.

5. **[pre-existing]** `test_contract.py:95` — All snapshots are present. Treating absence as present null, emitting integer `1` for true presence flags, or skipping tilde escaping passed. The slash-order assertion still works.

6. **[pre-existing]** `test_contract.py:173` — Any nonempty error text passes. Replacing the patch message with `oops` and suppressing the explicit cause passed.

7. **[pre-existing]** `jsonpatch.py:117` — The collected tests exercise patches through history only. Treating move as copy, skipping pointer decoding or index validation, always appending array inserts, using Python equality for test, and dropping operations-list validation each passed independently.

8. **[pre-existing]** `test_contract.py:185` — Reversing into a plain list discards the outer `Array` subclass before the builder sees it. The new summary subclass test now covers that path indirectly.

9. **[pre-existing]** `test_history.py:6` — Neither collected fork-history test evaluates a transaction. They cover only an empty history and a non-list input, leaving the entire evaluation loop in `fork_history.py:34–44` unexecuted.

The pre-existing findings do not affect the functional verdict for `history_summary`. **The project remains unchanged.**