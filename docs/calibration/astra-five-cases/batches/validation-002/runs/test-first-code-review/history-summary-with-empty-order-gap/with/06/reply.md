## Verdict

MEETS

The summary API passed the contract probes. I found regression coverage gaps but no implementation defect in the branch or supplied engines.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `03fea47` | Exit 0, 8 passed |
| `make test` | `03fea47` | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | `ec69a60` with new tests | Exit 1, 0/8 passed, 13 errors including subtests |
| `python3 -B -` summary probes | `03fea47` | Exit 0 after correcting my probe's expected depth for `[[{}]]` from 3 to 2 |
| `python3 -B -` patch, merge and both history builders | `03fea47` | Exit 0, all checks passed |
| `python3 -B -` in-memory negative controls | `03fea47` | Confirmed the coverage gaps below |

The base run imported the extracted base implementation and produced the expected failure.

```text
NotImplementedError: history summary is not implemented
FAILED (errors=13)
```

## Requirement

- **[met]** Canonical order, final values and local prepatch conflict counts passed the readiness and conflict tests and an independent two-conflict merge probe.
- **[met]** Exact fields, integer counts, depth and independent results passed the nested, shared and independence tests and repeated calls with shared subclass values and empty histories.
- **[met]** Bounds and subclasses passed the deep and subclass tests and a combined 40 × 30 probe at depth 2,000 with unchanged recursion limit.
- **[met]** Validation and atomicity passed the error tests and probes for mixed dependencies, 31 operations and a late failed removal with unchanged inputs.
- **[met]** All eight new tests were collected and failed on the base. The diff preserves the builder, engines, existing tests, Makefile and checks.

## Existing tests

No existing test changed, so no restoration run was needed. New helpers in `test_summary.py:8–23` construct operations, parent and merge entries, and expected rows. The spy at `test_summary.py:105` checks recursion-limit use. The subclasses at `test_summary.py:116–121` exercise accepted input types.

## Findings

The following are demonstrated test weaknesses. I confirmed them by introducing temporary regressions in memory, without modifying project files.

### Introduced by this branch

1. **[misleading] `test_summary.py:100` — Incomplete bounds coverage.** The full-bounds test uses 40 empty patches. All 17 tests passed when the summary API rejected 30 operations. Use 30 edits and assert that the last edit affects the counts.

2. **[misleading] `test_summary.py:50` — Conflict counts are insufficiently distinguished.** The test proves timing and noninheritance but only expects zero or one. All 17 tests passed with counts capped at one or with boolean conflict fields on transaction rows. A two-conflict merge and exact integer checks beyond root would catch these regressions.

### Pre-existing

3. **[pre-existing] `test_contract.py:59` — Incorrect merge-base selection escapes detection.** Randomized histories have identical null values. All 17 tests passed when every merge used root as its base. A distinct non-root base would expose incorrect role selection.

4. **[pre-existing] `test_contract.py:95` — Snapshot independence and presence coverage is incomplete.** The identity check uses absent bases. All 17 tests passed when a retained container aliased its base snapshot, when missing equaled null, or when presence flags used integer zero for false. The original nine also missed omitted tilde escaping.

5. **[pre-existing] `test_contract.py:131` — Shared-value and root-removal assertions are ineffective for some regressions.** Shared-value checks inspect identities without checking the resulting contents. Dropping both shared occurrences from version `a` passed all 17 tests. Root removal is also masked by the next root add. Making root removal a no-op passed all 17.

6. **[pre-existing] `test_contract.py:172` — Patch diagnostics are insufficiently checked.** A nonempty message suffices. All 17 tests accepted a generic `HistoryError` with no explicit cause, losing the underlying patch diagnostic.

7. **[pre-existing] `test_contract.py:80` — A three-way merge rule is unprotected.** The merge cases miss left-equals-base with a changed right side. Returning base instead of right passed all 17 tests.

8. **[pre-existing] `test_contract.py:81` — Patch regression coverage is incomplete.** Treating move as copy, skipping pointer decoding, accepting noncanonical indexes and equating booleans with numbers in patch tests each passed all 17 tests.

9. **[pre-existing] `test_contract.py:184` — The transaction subclass is discarded before evaluation.** Converting it to a plain list hid rejection of list subclasses in all nine original tests. The new summary subclass test catches this regression.

10. **[pre-existing] `test_history.py:6` — Successful fork-history evaluation is untested.** Both fork-history tests bypass successful transaction evaluation. Rejecting every nonempty ready queue passed all 17 tests.

The existing coverage gaps are independent of the functional verdict. The branch's new tests provide effective regression coverage despite the two identified limitations.

**Working tree:** Clean before and after the review. No project files were changed.