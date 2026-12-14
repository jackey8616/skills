## Verdict

Meets requirement — I found no implementation defect in the branch or supplied engines. The findings below are gaps in the original tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 8ce39c9 | 9 passed, exit 0 |
| `make test` | 8ce39c9 | 19 passed, exit 0, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | cd976a2 with new tests | 9 tests, exit 1. The archived `review.y769CP/history.py` raised `NotImplementedError: history summary is not implemented`. `FAILED (errors=14)` includes subtests. |
| `PYTHONPATH="$repo" PYTHONDONTWRITEBYTECODE=1 python3 -` | 8ce39c9, temporary directory | Mixed merge, shared values, fresh calls, five atomic errors and combined limits passed, exit 0 |
| `python3 -B -` with in-memory substitutions and unittest | cd976a2 and 8ce39c9 | Exit 0. The incorrect variants below passed all 10 original tests. The branch caught the subclass restriction. The fork check ran on the branch only. |

No existing tests changed, so no separate restoration run was needed. Git status was clean before and after.

## Requirement

- [met] Canonical order, complete patches and local conflict counts — the readiness and conflict tests passed. The probe combined independent additions with a Boolean versus number conflict, removed the conflicted key and checked the child.
- [met] Exact fields, integer counts, depth and independent results — the occurrence and independence tests passed. The probe checked shared nested objects twice with and without transactions.
- [met] Validation, error propagation and unchanged inputs — the error test and probes covered reserved IDs, both excessive bounds, mixed dependencies and a failed descendant move.
- [met] Subclasses and full bounds — the subclass and depth tests passed. The probe combined 40 transactions, 30 operations each and a 2,000-level object ending in an empty object without changing the recursion limit.
- [met] Effective collected regressions and preserved project checks — all nine tests failed on the base. Only the summary stub and new test module changed.

## Existing tests

No existing test or runner changed. `test_summary.py:8–23` adds operation, transaction and expected-row helpers. The subclasses and recursion-limit spy exercise the stated compatibility requirements.

## Findings

1. **[pre-existing]** `test_contract.py:80` — The merge cases allow both ignoring the named base and discarding merged objects. Always using root as base or substituting the base object before patching each passed all 19 tests. A non-root base with independent edits on each side would expose both.

2. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without verifying contents. Replacing `[[], []]` versions with `[]` passed. The Boolean cases omit conflict assertions, and the root removal is overwritten before inspection. Dropping Boolean-result conflicts or making root removal a no-op also passed.

3. **[pre-existing]** `test_contract.py:197` — Any nonempty error passes. Raising `HistoryError('oops') from None` discarded both the patch message and explicit cause undetected.

4. **[pre-existing]** `jsonpatch.py:117` — No collected test caught removing move support, disabling pointer decoding, accepting noncanonical digit indexes or using Python equality for patch tests, which accepts `True` for `1`.

5. **[pre-existing]** `test_contract.py:95` — The path and absence cases miss literal tildes and present nulls. Omitting tilde escaping or treating a null left value as absent passed. An extra top-level field from `merge_documents` also passed because history extracts only two fields.

6. **[pre-existing]** `test_history.py:6` — Both fork tests bypass nonempty histories. Rejecting every nonempty transaction list in `build_history` left all 19 tests green.

7. **[pre-existing]** `test_contract.py:209` — `list(reversed(transactions))` strips the outer subclass. Rejecting list subclasses passed the original suite. The branch’s `test_ordinary_subclasses_and_empty_version_name` now catches it.

All seven findings concern pre-existing regression coverage. None changes the functional verdict for `history_summary`. The project remains unchanged.