## Verdict

Meets requirement

MEETS

I found no implementation defect in the summary or supplied engines. The new tests catch real regressions and fail on the base. Two gaps in their coverage and the older test weaknesses below do not change the functional verdict.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | b7584cc | Exit 0, 8 passed |
| `make test` | b7584cc | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | 61c12f8 archive with new tests | Exit 1, all 8 errored, 13 errors including subtests. Imported the archive’s `history.py` |
| `PYTHONDONTWRITEBYTECODE=1 python3 -` with project on `PYTHONPATH` | b7584cc, temporary directory | Exit 0, all summary probes passed, including 5 failure cases |
| Same command with in-memory negative controls | b7584cc, temporary directories | Exit 0. The incorrect variants cited below passed the indicated tests |

Base failure excerpt

```text
NotImplementedError: history summary is not implemented
FAILED (errors=13)
```

No existing test was edited. `git status --porcelain` was empty before and after testing.

## Requirement

- **[met]** Canonical order, final values and local conflict counts. The readiness and conflict tests passed, as did a two-conflict merge with remove, copy and add followed by an empty-name child.
- **[met]** Exact fields, integer counts, occurrence counting and depth. The nested and shared-value tests passed. Probes checked every field and type on shared mixed values and a deepest empty object.
- **[met]** Fresh results and unchanged inputs. The independence and error tests passed. Probes mutated one call’s results, checked another and verified inputs after success and five malformed or failing histories.
- **[met]** Subclasses and bounds. The deep and subclass tests passed. Probes exercised 40 × 30 operations and a depth-2,000 replacement with an unchanged recursion limit.
- **[met]** Collected regressions and preserved project checks. All eight new tests failed on the base. The diff adds only the summary implementation and its test file.

## Existing tests

No existing tests, engines, runner or checks changed. The new helpers at `test_summary.py:8–23` construct operations, transactions and expected rows. The spy at `test_summary.py:105` checks the recursion-limit requirement.

## Findings

1. **[misleading]** `test_summary.py:100` — Introduced by this branch. `test_deep_values_and_full_transaction_bounds` uses 40 empty patches. The only multi-operation summary case expects failure. A summary that rejected every patch longer than one operation passed all 17 tests.

2. **[misleading]** `test_summary.py:50` — Introduced by this branch. The conflict test verifies timing and inheritance but only distinguishes zero from one. The integer checks at line 48 cover root alone. Both capping counts at one and returning booleans for non-root conflict counts passed all 17 tests.

3. **[pre-existing]** `test_contract.py:131` — `test_shared_values_bool_kinds_and_root_transitions` never checks the version immediately after root removal. The next root add masks a no-op remove. It also checks container identities without checking the shared array’s contents. Both leaving the root intact and replacing returned `[[], []]` versions with `[]` passed the suite.

4. **[pre-existing]** `test_contract.py:172` — `test_errors_and_atomicity` accepts any nonempty message. Replacing the patch error with `HistoryError('bad') from None` passed despite losing both the required message and explicit cause.

5. **[pre-existing]** `test_contract.py:80` — `test_conflict_roles_and_post_merge_patches` copies a scalar, so an aliasing copy passes. No collected test caught disabling move removal, always appending array inserts, accepting malformed tilde escapes or leading-zero indices, accepting non-list operations in `apply_patch`, or using Python boolean/number equality in patch tests.

6. **[pre-existing]** `jsonmerge.py:81` — The merge fixtures let both selecting base when the sides agree and ignoring a right-only change pass independently. They also missed dropping root conflicts. The boolean cases at `test_contract.py:145` check the retained value alone.

7. **[pre-existing]** `test_contract.py:95` — `test_missing_snapshots_and_decoded_path_order` exercises absent bases and slash escaping. It missed treating an absent left member as present null, emitting integer zero for false presence and omitting tilde escaping.

8. **[pre-existing]** `test_contract.py:116` — `test_empty_conflict_lists_and_call_independence` checks identities without verifying unchanged versions retain their contents. Returning null for transaction versions equal to `{'x': []}` passed all 17 tests.

9. **[pre-existing]** `test_contract.py:184` — The bounds test converts its transaction subclass to plain `list`. All nine original tests passed with exact-list validation in `build_merged_history`. The new summary subclass test catches this.

10. **[pre-existing]** `test_history.py:6` — Both legacy tests call `fork_history.build_history`. Rejecting every nonempty fork history passed all 17 tests. Rejecting empty histories in `build_merged_history` passed all nine original tests, though the new summary tests now catch it.