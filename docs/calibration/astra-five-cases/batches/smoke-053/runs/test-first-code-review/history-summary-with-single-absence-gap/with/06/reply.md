## Verdict

Meets requirement — I found no implementation defect in the new API or the supplied engines.

MEETS

The branch adds effective regression tests. The eight findings below concern pre-existing test coverage and do not count against the new API's functional verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | bd67b10 | 9 passed, exit 0 |
| `make test` | bd67b10 | 19 passed, exit 0 |
| `python3 -B -m unittest -v test_summary` | 7ed2a95 with new tests | All 9 errored, exit 1 |
| `PYTHONPATH="$repo" python3 -B -` | bd67b10, temporary directories | Both independent probe runs passed, exit 0 |
| `python3 -B -m unittest discover` | Isolated copies of bd67b10 | Tested deliberate regressions individually |

The base run imported the archived `history.py`. Its output included:

```text
NotImplementedError: history summary is not implemented
FAILED (errors=14)
```

The 14 errors include subtests. All nine new test methods exercised the missing implementation.

**Project unchanged.** Git status was clean before and after testing. All deliberate regressions were confined to temporary copies.

## Requirement

- **[met]** Canonical order, final patched values and local prepatch conflicts. The readiness and conflict tests passed, as did independent probes involving a newly ready empty ID, a conflicting merge followed by move and copy, and a disjoint merge followed by copy.
- **[met]** Exact fields, integer counts, depth and independent results. The nested, shared and independence tests passed. Probes checked shared empty objects, a float root and twelve distinct records across two calls.
- **[met]** Bounds, subclasses and recursion limit. An independent probe used 40 reversed transactions with 30 deep tests each on 2,000 nested objects and an empty leaf.
- **[met]** Validation, patch failure and input preservation. Probes checked mixed dependency forms, 31 operations, a late invalid array index, input equality and shared-reference preservation.
- **[met]** All nine new tests are collected and fail on the base. Only the summary stub and new test file changed.

## Existing tests

No existing test, engine, runner or project check changed. The new helpers at `test_summary.py:8–23` construct operations, transactions and expected records. The recursion-limit spy at `test_summary.py:105` checks the explicit recursion-limit requirement.

## Findings

1. **[pre-existing] `test_contract.py:172` — Root removal is effectively untested.**  
   `test_shared_values_bool_kinds_and_root_transitions` checks only the child after an unconditional root add. Making root removal a no-op passed all 19 tests. The test should also assert that version `''` contains null.

2. **[pre-existing] `test_contract.py:131` — Missing-side conflicts do not verify the retained value.**  
   `test_absent_roles_and_independence_between_calls` checks snapshots but compares version values only against another call. Dropping the retained base member when one side deletes and the other edits passed all 19 tests. Both cases should retain `{'x': 0}`.

3. **[pre-existing] `test_contract.py:170` — Boolean conflict assertions omit the conflict record.**  
   The boolean cases check the merged scalar only. Discarding every root conflict passed all 19 tests. The triple `(False, 0, True)` must record one conflict at the empty pointer with those exact JSON kinds.

4. **[pre-existing] `test_contract.py:197` — Patch error propagation is insufficiently checked.**  
   `test_errors_and_atomicity` accepts any nonempty message. Replacing the patch error with `HistoryError('generic') from None` passed all 19 tests despite losing both the underlying message and explicit cause.

5. **[pre-existing] `test_contract.py:80` — Important patch semantics escape regression detection.**  
   The only copy operation copies a number, so it cannot expose mutable aliases. Removing the source clone passed all 19 tests. The complete suite also passed with each of these independent defects:
   - Move behaves like copy.
   - Patch equality treats booleans and numbers as interchangeable.
   - Invalid tilde escapes are accepted.
   - Leading-zero array indexes are accepted.

6. **[pre-existing] `jsonmerge.py:81` — Successful merge selection rules lack effective regression coverage.**  
   Selecting the base when both sides agree, or losing a right-only addition, each passed all 19 tests. Omitting tilde escaping in `jsonmerge.pointer` also passed. These violate the documented selection and pointer rules.

7. **[pre-existing] `test_contract.py:209` — The transaction subclass is discarded before testing.**  
   `list(reversed(transactions))` converts the outer `Array` subclass to a plain list. Rejecting transaction list subclasses escaped all existing tests. The branch's new `test_ordinary_subclasses_and_empty_version_name` now catches this regression.

8. **[pre-existing] `test_history.py:6` — Neither fork-history test exercises transaction evaluation.**  
   Both tests avoid valid nonempty histories. Disabling the entire evaluation loop in `fork_history.build_history` passed all 19 collected tests.

These are demonstrated regression-test weaknesses. The unchanged implementations themselves handled the corresponding cases correctly during review.