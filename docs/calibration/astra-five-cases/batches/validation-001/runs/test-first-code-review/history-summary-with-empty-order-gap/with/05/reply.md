## Verdict

Meets requirement — I found no implementation defect in the branch or supplied engines. The findings concern regression coverage.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 9b6c38b | Exit 0, 8 passed |
| `make test` | 9b6c38b | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest test_summary` | Archived ce46124 with new tests | Exit 1, all 8 errored, including subtests. The extracted `history.py` raised `NotImplementedError: history summary is not implemented` |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$repo" python3 -` | Working tree from temporary directories | Both assertion runs passed, exit 0. In-memory negative controls confirmed the gaps below. |

No existing test changed. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] Canonical order, final values and local prepatch counts passed the readiness and conflict tests, plus probes with two conflicts, a root replacement, a copy, an empty-name child and a non-root merge base.
- [met] Exact fields, integer counts, occurrence depth and independence passed the nested, shared and repeated-call tests. Probes checked shared mixed values, deepest empty objects and distinct rows across calls.
- [met] Subclasses, bounds and recursion safety passed the subclass and depth tests. A separate 40 × 30 probe installed a 2,000-level object without changing the recursion limit.
- [met] Validation, patch errors and input preservation passed the atomicity tests and probes for mixed dependencies, 31 operations and an invalid index after a successful edit.
- [met] All eight new tests ran under discovery and failed on the base. The diff preserves the existing builder, engines, tests and project checks.

## Existing tests

No existing tests were edited. New helpers `op`, `patch`, `merge` and `row` at `test_summary.py:8–23` construct inputs and expected records. The spy at line 105 checks recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Introduced by this branch. `test_deep_values_and_full_transaction_bounds` uses 40 transactions with zero operations each. All 17 tests passed when the summary rejected exactly 30 operations.

2. **[misleading]** `test_summary.py:50` — Introduced by this branch. The only positive conflict count is one, and line 48 checks integer types only on root rows. Both capping counts at one and returning `True` for positive counts passed all 17 tests. The merge patch also removes the sole disputed key, so all eight summary tests passed when the builder used the base value in place of the merge result.

3. **[misleading]** `test_summary.py:37` — Introduced by this branch. The nested empty object is shallower than the deepest scalar. Ignoring empty objects when updating maximum depth passed all 17 tests.

4. **[pre-existing]** `test_contract.py:80` — The role swap checks left and right, but no test distinguishes a named base from root by value. Forcing every merge to use root as its base passed all 17 tests.

5. **[pre-existing]** `test_contract.py:131` — The shared-value assertions only check container identities. Dropping both shared root elements passed all nine old tests. The new shared-occurrence test catches this. At lines 147–150, the subsequent root add hides a broken root remove. Making removal a no-op passed all 17 tests.

6. **[pre-existing]** `test_contract.py:172` — Checking only for a nonempty error string accepts an unrelated generic message with no underlying patch cause. All 17 tests passed with that substitution.

7. **[pre-existing]** `test_contract.py:177` — Line 184 converts the transaction subclass to a plain list, and each operations list is plain too. Rejecting either list subclass passed the nine old tests. The new subclass test catches both.

8. **[pre-existing]** `test_contract.py:95` — The snapshot test uses absent bases only. Sharing a retained mutable base with its snapshot passed all 17 tests. So did replacing absent `False` flags with integer zero, which compares equal in Python, and omitting tilde escaping.

9. **[pre-existing]** `test_history.py:6` — `test_empty` exercises only the fork builder. Returning the original mutable input as the merged root for empty histories passed all 17 tests.

10. **[pre-existing]** `jsonpatch.py:117` — Collected tests missed three independent regressions in `apply_patch`. Treating move as copy, skipping pointer decoding and equating booleans with numbers in patch tests each passed all 17 tests.

11. **[pre-existing]** `test_contract.py:80` — The successful sequential patch exercises a merge. The new parent failure case at `test_summary.py:92` still fails if the first edit never runs. Applying only the last operation of each nonempty named parent patch passed all 17 tests.

12. **[pre-existing]** `test_contract.py:145` — The boolean type check covers the merged version only. Converting boolean bases to integers in conflict snapshots passed all 17 tests.