## Verdict

Meets requirement

MEETS

I found no implementation defect in the summary or supplied engines. The new tests exercise the API and fail on the base. The findings below identify specific regressions the tests still allow.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | b9da5a9 | Exit 0, 8 passed |
| `make test` | b9da5a9 | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | e9c20c8 archive with new tests, verified local import | Exit 1, all 8 errored including subtests, `FAILED (errors=13)` and `NotImplementedError: history summary is not implemented` |
| `PYTHONPATH="$PWD" python3 -B -` from a temporary harness | b9da5a9 | Exit 0, all four probe groups passed |
| `python3 -B -c` with isolated in-memory substitutions | b9da5a9 | Exit 0, 14 controls. All 9 old tests passed each time. The new tests caught two substitutions. |

## Requirement

- [met] Canonical order, exact fields, occurrence counts and depth. The readiness, nested and shared-value tests passed, as did a probe with shared subclass arrays, mixed scalars and a newly ready child.
- [met] Final values and local conflicts. The conflict test passed. A probe with two conflicts, root replacement and a nested add returned depth 3 and conflict counts 2 then 0 for the child.
- [met] Independent results and unchanged inputs. The independence and error tests passed. Probes checked repeated empty and populated calls, shared input identity, invalid dependencies, excess bounds and a late invalid index.
- [met] Subclasses and full bounds. The deep and subclass tests passed. A combined 40 × 30 probe with 2,000 nested objects preserved the recursion limit.
- [met] Collected regression tests fail on the base. Only the summary stub and new test file changed. Git status was clean before and after.

## Existing tests

No existing test or runner changed. In `test_summary.py:8–23`, the new helpers construct operations, parent and merge entries, and expected rows. The mock at line 105 monitors recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Introduced. The full-bounds test uses 40 empty patches. No successful summary case uses multiple operations. Rejecting exactly 30 operations in the summary passed all 17 tests.

2. **[misleading]** `test_summary.py:50` — Introduced coverage gap. Only one conflict is expected, and line 48 checks integer types only for root. Returning a boolean conflict flag for every other row passed all 17 tests. Two conflicts in one merge would expose both errors.

3. **[pre-existing]** `test_contract.py:80` — The role test uses root as base. Other non-root bases have indistinguishable values. Always merging against root passed all 17 tests, as did disabling the left-equals-base selection rule in a separate run.

4. **[pre-existing]** `test_contract.py:131` — The shared-value case checks identities without checking contents. Replacing the shared-array versions with empty arrays passed. The boolean cases omit conflict assertions, and the root-removal case checks only the subsequent overwrite. Dropping boolean-result conflicts or making root removal a no-op also passed.

5. **[pre-existing]** `test_contract.py:152` — The patch failure check accepts any nonempty message. Replacing the underlying message and cause with `HistoryError('error') from None` passed.

6. **[pre-existing]** `test_contract.py:95` — Snapshot equality accepts integer zero for an absent member’s boolean `present` flag. That substitution passed all 17 tests.

7. **[pre-existing]** `test_contract.py:184` — Converting the transaction subclass to a plain list before calling the builder hides rejection of list subclasses. The new summary subclass test catches this.

8. **[pre-existing]** `jsonpatch.py:130` — No collected test exercises move or distinguishes boolean and numeric equality in a patch test. Treating move as copy or using Python equality for test passed all 17 tests.

9. **[pre-existing]** `test_history.py:6` — Both tests call the fork builder. Rejecting all nonempty fork histories passed the suite. Rejecting empty merged histories passed all nine old tests, though the new summary tests catch it.