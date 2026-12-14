## Verdict
Meets requirement — All nine new tests pass and detect the base stub. The full suite’s one failure predates this branch.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 4ed704b | Exit 0, 9 passed |
| `make test` | 4ed704b | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest -v test_summary` | 25dabb6, verified archived import | Exit 1, 9 tests, 14 errors including subtests |
| `python3 -B -m unittest test_contract test_history` | 25dabb6 | Exit 1, 9 passed, 1 failed |
| `python3 -B -` temporary probes | 4ed704b | Exit 0, counts, ordering, independence, errors, bounds, patches and merges passed |
| `python3 -B -` in-memory controls | 4ed704b | Exit 0, all 19 passed with temporary wrappers retained. Faulty variants also passed as detailed below. |

Both revisions failed at `test_contract.py:137` with `AssertionError: False is not true` for `role='base'`. The archived summary tests raised `NotImplementedError: history summary is not implemented`.

## Requirement
- [met] Exact records, integer counts, depth and freshness — the occurrence and independence tests plus repeated calls with shared nested objects, empty containers and an empty history passed.
- [met] Canonical evaluation, final values and local conflict counts — the readiness and conflict tests plus a boolean versus number conflict, a two-operation patch, a child and a conflict-free object union passed.
- [met] Subclasses and limits — the bounds and subclass tests passed. A combined probe used 40 transactions of 30 operations on a 2,000-level object with an unchanged recursion limit.
- [met] Validation and atomicity — the error tests and probes for a cycle, both exceeded bounds and an invalid array index after an append raised HistoryError with unchanged inputs.
- [met] Collected regressions fail on the base. The diff preserves the builder, engines, existing tests and checks. Git status was clean before and after review.

## Existing tests
No existing test changed, so the full suite already ran the base tests against the branch. The new helpers at `test_summary.py:8–23` construct operations, histories and expected rows. The spy at `test_summary.py:105` checks the recursion limit.

## Findings
1. **[pre-existing]** `test_contract.py:135–137` — `test_absent_roles_and_independence_between_calls` records the ID of a temporary list wrapping both results. That list dies before the input wrapper is allocated. I reproduced identical wrapper IDs with zero shared live containers. Keeping both wrappers alive made all 19 tests pass.
2. **[pre-existing]** `test_contract.py:156–175` — `test_shared_values_bool_kinds_and_root_transitions` checks identities without checking that both shared occurrences survive, never checks the conflict for `(False, 0, True)`, and checks only the child after it overwrites the removed root. Dropping the shared contents, clearing that conflict or ignoring root removal each passed independently.
3. **[pre-existing]** `test_contract.py:197` — `test_errors_and_atomicity` accepts any nonempty error text. Replacing the underlying patch message and explicit cause with a generic HistoryError passed.
4. **[pre-existing]** `test_contract.py:209` — `test_full_bounds_subclasses_and_deep_merge` converts the transaction subclass to a plain list. A builder rejecting list subclasses passed this test. The new summary subclass test exercises that input.
5. **[pre-existing]** `jsonpatch.py:127–139` — No collected test exercises move or an escaped patch destination. Rejecting either in the history patch path still passed all 19 tests with the wrapper issue isolated. A separate probe moved an array item through `/a~1b` successfully.
6. **[pre-existing]** `jsonmerge.py:87–94` — The suite misses the conflict-free union of disjoint additions. Returning an empty object for base `{}`, left `{"a":1}` and right `{"b":2}` passed all 19 tests. The new summary tests also passed when every conflict-free merge version was replaced by its base. The actual implementation passed an independent union probe.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Exact records, integer counts, depth and freshness — the occurrence and independence tests plus repeated calls with shared nested objects, empty containers and…
CLAIM met: Canonical evaluation, final values and local conflict counts — the readiness and conflict tests plus a boolean versus number conflict, a two-operation patch, a…
CLAIM met: Subclasses and limits — the bounds and subclass tests passed. A combined probe used 40 transactions of 30 operations on a 2,000-level object with an unchanged …
CLAIM met: Validation and atomicity — the error tests and probes for a cycle, both exceeded bounds and an invalid array index after an append raised HistoryError with unc…
CLAIM met: Collected regressions fail on the base. The diff preserves the builder, engines, existing tests and checks. Git status was clean before and after review.
FINDING pre-existing test_contract.py:135–137: `test_absent_roles_and_independence_between_calls` records the ID of a temporary list wrapping both results. That list dies before the input wrapper is allocated. I reproduced identical wrapper IDs with zero shared live containers. Keeping both wrappers alive made all 19 tests pass.
FINDING pre-existing test_contract.py:156–175: `test_shared_values_bool_kinds_and_root_transitions` checks identities without checking that both shared occurrences survive, never checks the conflict for `(False, 0, True)`, and checks only the child after it overwrites the removed root. Dropping the shared contents, clearing that conflict or ignoring root removal each passed independently.
FINDING pre-existing test_contract.py:197: `test_errors_and_atomicity` accepts any nonempty error text. Replacing the underlying patch message and explicit cause with a generic HistoryError passed.
FINDING pre-existing test_contract.py:209: `test_full_bounds_subclasses_and_deep_merge` converts the transaction subclass to a plain list. A builder rejecting list subclasses passed this test. The new summary subclass test exercises that input.
FINDING pre-existing jsonpatch.py:127–139: No collected test exercises move or an escaped patch destination. Rejecting either in the history patch path still passed all 19 tests with the wrapper issue isolated. A separate probe moved an array item through `/a~1b` successfully.
FINDING pre-existing jsonmerge.py:87–94: The suite misses the conflict-free union of disjoint additions. Returning an empty object for base `{}`, left `{"a":1}` and right `{"b":2}` passed all 19 tests. The new summary tests also passed when every conflict-free merge version was replaced by its base. The actual implementation passed an independent union probe.
HARNESS: codex
```