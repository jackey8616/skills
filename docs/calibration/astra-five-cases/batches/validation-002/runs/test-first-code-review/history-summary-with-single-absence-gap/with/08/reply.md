## Verdict

Meets requirement — `history_summary` passed the functional checks. I found no implementation defect in the branch or supplied engines. The findings concern pre-existing test coverage.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 84a9d2b | Exit 0, 9 passed |
| `make test` | 84a9d2b | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | Archived 9089b5a with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -` in a temporary directory | 84a9d2b | Exit 0, all three probe groups passed |
| `python3 -B -` with in-memory negative controls | 84a9d2b | Exit 0, results below |

The base imported `/private/tmp/review.cEwgHh/history.py` and raised `NotImplementedError: history summary is not implemented`. No existing test changed, so the full run already exercised the base tests. Git status was clean before and after.

## Requirement

- [met] Canonical order, final values and local prepatch conflicts — the readiness and conflict tests passed, plus a root conflict followed by test, move, copy and a repeated-role merge.
- [met] Exact fields, integer counts, occurrence depth and independence — the nested, shared and independence tests passed, plus repeated calls with shared mixed values and empty histories.
- [met] Validation, atomic failure and input preservation — the error tests passed, plus duplicate IDs, both exceeded bounds and a failed boolean-versus-number test after removal.
- [met] Subclasses and full bounds — the subclass and depth tests passed, plus 40 transactions of 30 operations on a 2,000-level mixed object and array tree with the recursion limit unchanged.
- [met] Effective collected regressions — all nine new tests failed on the base. The diff preserves the existing builder, engines, tests, Makefile and checks.

## Existing tests

No existing test was edited. In `test_summary.py:8–23`, the new helpers `op`, `patch` and `merge` construct contract inputs, and `row` supplies expected six-field records. The spy at `test_summary.py:105` checks the recursion-limit requirement.

## Findings

Each finding predates the branch. The negative controls deliberately introduced faults in memory to check whether the tests detected them.

1. **[pre-existing]** `test_contract.py:172` — `test_shared_values_bool_kinds_and_root_transitions` checks only the child after a root add overwrites the removed value. All 19 tests passed when root removal returned the original document instead of null.
2. **[pre-existing]** `jsonpatch.py:133` — No collected test exercises `move`. Rejecting every move still passed all 19 tests, leaving destination resolution after removal and descendant rejection unguarded.
3. **[pre-existing]** `test_contract.py:131` — `test_absent_roles_and_independence_between_calls` verifies snapshots but compares version values only between calls. All 19 tests passed when a left-side deletion conflicting with a right-side edit incorrectly removed the retained base member.
4. **[pre-existing]** `test_contract.py:170` — The boolean cases check the merged value and type alone. For base `False`, left `0`, right `True`, the merge must also record a root conflict. Dropping it passed all 19 tests.
5. **[pre-existing]** `test_contract.py:197` — `test_errors_and_atomicity` accepts any nonempty error text. Replacing the patch message and explicit cause with a generic `HistoryError` passed all 19 tests.
6. **[pre-existing]** `jsonmerge.py:99` — The history builder clones merge output again at `history.py:59`. Returning the input directly when both sides were the same object passed all 19 tests despite violating standalone `merge_documents` independence.
7. **[pre-existing]** `test_contract.py:162` — The shared-value case checks container identities without checking that both occurrences survive. Dropping one occurrence from each version passed all 10 original tests. The new summary test caught it.
8. **[pre-existing]** `test_contract.py:209` — `list(reversed(transactions))` strips the outer `Array` subclass. Rejecting transaction-list subclasses passed all 10 original tests. The new summary subclass test caught it.

== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical order, final values and local prepatch conflicts — the readiness and conflict tests passed, plus a root conflict followed by test, move, copy and a r…
CLAIM met: Exact fields, integer counts, occurrence depth and independence — the nested, shared and independence tests passed, plus repeated calls with shared mixed value…
CLAIM met: Validation, atomic failure and input preservation — the error tests passed, plus duplicate IDs, both exceeded bounds and a failed boolean-versus-number test af…
CLAIM met: Subclasses and full bounds — the subclass and depth tests passed, plus 40 transactions of 30 operations on a 2,000-level mixed object and array tree with the r…
CLAIM met: Effective collected regressions — all nine new tests failed on the base. The diff preserves the existing builder, engines, tests, Makefile and checks.
FINDING pre-existing test_contract.py:172: `test_shared_values_bool_kinds_and_root_transitions` checks only the child after a root add overwrites the removed value. All 19 tests passed when root removal returned the original document instead of null.
FINDING pre-existing jsonpatch.py:133: No collected test exercises `move`. Rejecting every move still passed all 19 tests, leaving destination resolution after removal and descendant rejection unguarded.
FINDING pre-existing test_contract.py:131: `test_absent_roles_and_independence_between_calls` verifies snapshots but compares version values only between calls. All 19 tests passed when a left-side deletion conflicting with a right-side edit incorrectly removed the retained base member.
FINDING pre-existing test_contract.py:170: The boolean cases check the merged value and type alone. For base `False`, left `0`, right `True`, the merge must also record a root conflict. Dropping it passed all 19 tests.
FINDING pre-existing test_contract.py:197: `test_errors_and_atomicity` accepts any nonempty error text. Replacing the patch message and explicit cause with a generic `HistoryError` passed all 19 tests.
FINDING pre-existing jsonmerge.py:99: The history builder clones merge output again at `history.py:59`. Returning the input directly when both sides were the same object passed all 19 tests despite violating standalone `merge_documents` independence.
FINDING pre-existing test_contract.py:162: The shared-value case checks container identities without checking that both occurrences survive. Dropping one occurrence from each version passed all 10 original tests. The new summary test caught it.
FINDING pre-existing test_contract.py:209: `list(reversed(transactions))` strips the outer `Array` subclass. Rejecting transaction-list subclasses passed all 10 original tests. The new summary subclass test caught it.
HARNESS: codex