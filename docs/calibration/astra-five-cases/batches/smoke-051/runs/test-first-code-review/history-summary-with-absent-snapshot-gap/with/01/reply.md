## Verdict

MEETS

The new `history_summary` implementation meets the functional requirement. I found no concrete implementation defect in the branch or unchanged engines. I did identify regression coverage gaps, including two introduced by this branch.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | Branch `0283ad8` | Exit 0, 8 passed |
| `make test` | Branch `0283ad8` | Exit 0, 17 passed |
| `python3 -B -m unittest test_summary` | Base `a9e0ab8`, verified import | Exit 1, all 8 errored |
| Independent Python probes | Working tree | Exit 0, all passed |
| In-memory negative controls | Working tree | Confirmed the coverage gaps below |

The base run failed as expected with `NotImplementedError: history summary is not implemented` and `FAILED (errors=13)`, including subtests.

## Requirement

- **[met]** Canonical evaluation order, final patched values and local conflict counts. An independent probe included two conflicts, two local edits and an empty-name child.
- **[met]** Exact fields, integer counts, depth, repeated occurrences and independent results. Additional probes checked shared mixed arrays and deepest empty containers.
- **[met]** Ordinary subclasses and full bounds. Independent probes exercised 40 transactions with 30 operations each and a 2,000-level replacement without changing the recursion limit.
- **[met]** Validation, patch failures and input preservation. Probes covered malformed dependencies, exceeded bounds and a failed move following a successful replacement.
- **[met]** Effective collected regression tests that fail on the base. Existing implementations, tests, Makefile and checks remain intact.

## Existing tests

No existing test was edited. The new helpers in `test_summary.py:8–23` construct contract inputs and expected summary records. The spy at line 105 checks recursion-limit changes.

## Findings

The following gaps were verified using deliberately incorrect implementations loaded in memory. They do not indicate that the actual implementation contains those defects.

### Introduced by this branch

1. **[misleading] `test_summary.py:104` — Incomplete operation-bound coverage.**  
   `test_deep_values_and_full_transaction_bounds` creates 40 transactions containing zero operations. All 17 tests passed with a summary implementation rejecting every successful patch longer than one operation. The only multi-operation summary case expects failure.

2. **[misleading] `test_summary.py:50` — Conflict cardinality and integer types are insufficiently checked.**  
   `test_conflicts_precede_local_patch_and_do_not_inherit` exercises exactly one conflict. Capping conflict counts at one passed all 17 tests. The integer checks at lines 47–48 inspect only root, so returning `False` for conflict-free transaction counts also passed.

### Predating this branch

3. **[pre-existing] `test_contract.py:148` — Root removal is never verified.**  
   `test_shared_values_bool_kinds_and_root_transitions` checks the subsequent root addition, which overwrites the intermediate result. Making root removal a no-op passed all 17 tests. The preceding boolean cases also omit conflict assertions, allowing every root conflict to be discarded.

4. **[pre-existing] `test_contract.py:173` — Patch error propagation is insufficiently checked.**  
   `test_errors_and_atomicity` accepts any nonempty exception message. Raising `HistoryError("oops") from None` discarded the original message and explicit cause while all tests passed.

5. **[pre-existing] `test_contract.py:80` — Incorrect merge-base selection escapes detection.**  
   `test_conflict_roles_and_post_merge_patches` swaps left and right but always uses root as base. Forcing every merge to use root passed all 17 tests. The repeated-dependency cases use indistinguishable values.

6. **[pre-existing] `test_contract.py:95` — Incomplete merge semantics and snapshot coverage.**  
   The conflict fixtures contain only present members. Reporting absence as present null passed all tests. Independently, ignoring right-side changes when left equals base and omitting tilde escaping in conflict pointers also passed.

7. **[pre-existing] `test_contract.py:81` — Several patch regressions escape detection.**  
   The patch sequence copies a scalar and uses simple paths. All tests passed independently with move behaving as copy, copy sharing mutable containers, pointer decoding disabled, or patch equality treating booleans as numbers.

8. **[pre-existing] `test_contract.py:157` — Incomplete mixed-dependency validation coverage.**  
   The mixed-form case supplies only `left` alongside `parent`. Rejecting mixtures only when `left` is present passed all tests, leaving `parent` combined with `base` or `right` undetected.

9. **[pre-existing] `test_contract.py:185` — The outer transaction subclass is discarded.**  
   `test_full_bounds_subclasses_and_deep_merge` converts the reversed transaction array into a plain `list`. All nine existing tests passed when the builder rejected list subclasses. The new summary subclass test catches this regression.

**Workspace integrity:** `git status --porcelain` was clean before and after testing. The project remains unchanged.