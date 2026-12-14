## Verdict

MEETS

The new `history_summary` implementation meets the functional requirement. I found no implementation defect in the new API or the supplied engines. The findings below are regression coverage gaps, demonstrated using temporary mutations outside the project.

The working tree remained clean.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `7e32927` | Exit 0, 8 passed |
| `make test` | `7e32927` | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest test_summary` | Base `ef96c15` with new tests | Exit 1, all 8 errored, 13 errors including subtests |
| Independent Python probes | `7e32927` | Exit 0, all passed after correcting an expected depth in my probe |
| `python3 -B -m unittest discover` per temporary mutation | Copies of `7e32927` | Each mutation cited below passed all 17 tests |

The base run imported the extracted base's `history.py` and failed as expected.

```text
NotImplementedError: history summary is not implemented
```

## Requirement

- **[met]** Canonical order, complete patches and version-local conflict counts. The readiness and conflict tests passed, as did a two-conflict merge with a two-operation patch and an empty-name child.
- **[met]** Exact fields, integer counts, depth and independent results. The nested, shared and independence tests passed. I also checked shared subclass containers ending in empty arrays, repeated calls and caller mutation.
- **[met]** Subclasses and bounds. A reversed 40-entry chain with 30 operations per entry and a 2,000-level replacement passed with recursion-limit changes blocked.
- **[met]** Atomic errors and input preservation. The error test and probes for mixed dependencies, both exceeded bounds and an invalid descendant move after an append passed.
- **[met]** Effective collected regressions fail on base. The diff preserves the builder, engines, existing tests, Makefile and project checks.

## Existing tests

No existing test changed. The new helpers in `test_summary.py:8–23` construct operations, dependencies and expected rows. The spy at line 105 checks the recursion limit. Lines 116–121 define subclass fixtures.

## Findings

### Introduced by this branch

1. **[misleading] `test_summary.py:100` — Incomplete bounds coverage.**  
   `test_deep_values_and_full_transaction_bounds` uses 40 empty patches. A modified summary implementation that rejects exactly 30 operations still passed every test. Exercise a 30-operation patch whose last operation changes the summary.

2. **[misleading] `test_summary.py:50` — Conflict counts can be incorrect without detection.**  
   The conflict test checks only zero and one. Capping counts at one or returning booleans for non-root conflicts passed because the strict type assertions at lines 47–48 cover only root. Add a two-conflict merge and check integer types on transaction rows.

### Pre-existing

3. **[pre-existing] `test_contract.py:80` — Merge base selection and one-sided changes.**  
   The role test swaps left and right but always uses root as base. Forcing every merge to use root passed. So did retaining base when only right changed. Use a distinct named base and verify both one-sided changes.

4. **[pre-existing] `test_contract.py:131` — Deep equality and boolean conflicts.**  
   The shared-value case checks identities alone. Replacing deep left/right equality with object identity passed. The boolean cases also omit conflict assertions, so dropping the root conflict for `(False, 0, True)` passed.

5. **[pre-existing] `test_contract.py:147` — Root removal is unverified.**  
   The subsequent root add overwrites the result of root removal. Making removal a no-op passed. Assert that version `''` is null before checking `next`.

6. **[pre-existing] `test_contract.py:95` — Snapshot types and independence.**  
   The snapshot checks use absent bases and Python equality. Returning integer zero for false or reusing a mutable present base as its snapshot passed. Check flag identity and mutate a retained container snapshot independently.

7. **[pre-existing] `test_contract.py:172` — Patch error propagation.**  
   Any nonempty error message passes. Replacing the underlying patch message and cause with `HistoryError('failed') from None` went undetected.

8. **[pre-existing] `test_contract.py:81` — Ineffective patch-engine regression coverage.**  
   Copying a scalar cannot expose aliasing. Removing the copy clone passed. No collected case exercises move or escaped patch paths. Treating move as copy, skipping pointer decoding, bypassing canonical index or required-value checks, and using Python equality for patch tests each passed independently.

9. **[pre-existing] `test_history.py:6` — Fork-history evaluation is untested.**  
   Both fork-history tests avoid valid nonempty histories. Disabling the entire evaluation loop in `fork_history.build_history` passed.

These coverage gaps warrant additional regression tests. The independent probes confirmed the new API's required behavior, and the pre-existing gaps do not affect its functional verdict.