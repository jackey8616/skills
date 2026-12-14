## Functional verdict

MEETS

The branch implements `history_summary` correctly against the stated requirements. I found no concrete implementation defect in the new API or the unchanged engines. I did find regression coverage gaps, including several that predate this branch.

## Findings

Each finding below was verified by introducing an incorrect implementation in a temporary copy and confirming that all 17 collected tests still passed.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` | Only exercises a single conflict. Returning `int(bool(conflicts))` instead of the actual conflict count passes. No test requires a count greater than one. |
| `test_summary.py:43–48` | Integer type assertions cover only root-only histories. Returning boolean conflict counts for every transaction passes because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:100–113` | The full-bounds test uses 40 transactions with zero operations each. An implementation rejecting every transaction with more than one operation passes the entire suite. Successful multi-operation summary evaluation and the 30-operation boundary remain untested. |
| `test_summary.py:37–48, 61–70` | The depth tests do not require a nested empty object to establish maximum depth. An implementation ignoring object occurrences when calculating depth passes. For example, `{"x": {}}` must have depth 1. |

These gaps weaken coverage, but the new tests are effective overall and satisfy the requirement to add collected regressions that fail on the base.

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:59–93` | Merge-base selection is insufficiently tested. Always using `root` as the merge base passes, even when a different base is specified. The randomized ordering cases use indistinguishable version values. |
| `test_contract.py:80–114` | Conflict non-inheritance is tested for a parent child, but not for a subsequent merge consuming a conflicted version. Inheriting the left version's conflicts during every merge passes. |
| `test_contract.py:131–150` | Root removal is never checked immediately. The subsequent root addition overwrites its result, allowing root removal implemented as a no-op to pass. |
| `test_contract.py:131–146` | The boolean merge cases check the selected value but omit the expected root conflict. Suppressing every root-level conflict passes. |
| `test_contract.py:152–175` | Patch-error propagation only requires a nonempty message. Replacing the underlying error with `HistoryError('bad')` and suppressing its cause passes despite violating the contract. |
| `jsonpatch.apply_patch`, `jsonpatch.pointer`, `jsonpatch.equal` | No collected test detects implementing move as copy, omitting pointer escape decoding, using Python equality for patch tests, or accepting non-list operation collections directly. |
| `jsonmerge.merge_documents`, `jsonmerge.pointer` | The suite misses removal of the left-equals-base selection rule, replacing deep left/right equality with identity, and omission of tilde escaping in conflict paths. |
| `test_contract.py:95–114` | Snapshot presence flags are compared using ordinary dictionary equality. Returning integer `0` instead of `False` for absent snapshots passes. |

## Verification

- Reviewed all implementation files, all collected tests, and the three contracts.
- Confirmed that only `history.py` and the new `test_summary.py` differ from `main`. The existing history builder, engines, tests, Makefile and project checks remain intact.
- **Branch:** all 17 collected tests passed.
- **Base with new tests:** all eight new test methods failed against the unimplemented summary API.
- Additional checks passed for multiple simultaneous conflicts, a non-root merge base, subsequent merge non-inheritance, ordinary subclasses, and the combined 40-transaction, 30-operation, 2000-level bounds.

The working tree remains clean. All experimental changes were confined to a temporary copy.