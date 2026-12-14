## Verdict

Meets requirement — I found no implementation defect in the summary API or supplied engines. The findings below are gaps in unchanged tests.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 16a7023 | Exit 0, 9 passed |
| `make test` | 16a7023 | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | 45f9988 with new tests | Exit 1, all 9 errored, 14 errors including subtests. Verified import from the temporary archive |
| `python3 -B -` with independent summary assertions | Working tree | Exit 0, all probes passed |
| `python3 -B -` with in-memory changes and unittest | Working tree | Exit 0, missed regressions detailed below |

Base failure was `NotImplementedError: history summary is not implemented`. No existing test was edited, moved or deleted. Git status was clean before and after.

## Requirement

- **[met]** Canonical order, complete patches and local prepatch conflicts. The readiness and conflict tests passed, as did a probe where a newly ready `!` outranked `雪`, replaced a conflicted root and passed zero conflicts to its child.
- **[met]** Exact fields, integer counts, depth, subclasses and independent results. The occurrence, subclass and independence tests passed. A repeated nested object produced 4 objects, 3 arrays, 8 scalars and depth 3. Repeated calls with and without transactions shared no rows.
- **[met]** Full bounds and stable recursion limit. The depth and full patch tests passed. A combined probe used 40 transactions with 30 replacements each and 2,000 nested objects ending in an empty array.
- **[met]** Atomic errors and input preservation. The error tests passed. Additional probes checked a cycle, mixed dependencies, a descendant move and 31 operations against saved inputs.
- **[met]** Effective collected regressions and preserved project checks. All nine new tests failed on base and passed on the branch. Only the summary stub and new test file changed.

## Existing tests

No existing tests changed. The new helpers `op`, `patch`, `merge` and `row` at `test_summary.py:8–23` construct inputs and expected records. The spy at line 105 checks recursion-limit changes.

## Findings

1. **[pre-existing]** `test_contract.py:59` — The readiness cases use identical null versions. Even forcing every merge to use root as its base while keeping the dependency graph intact passed all 19 tests. A distinct nonroot base would expose the wrong retained value.

2. **[pre-existing]** `test_contract.py:117` — The absent-role cases check snapshots and independence but never assert the merged document. The old suite accepted inserting null for an absent base. The new summary tests catch that case, but all 19 still accepted null instead of the retained base when one side deleted a member.

3. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without checking multiplicity. Dropping a repeated occurrence passed the old suite. The new summary test catches it. The same old test checks only the child after root removal, so ignoring removal passed all 19. It also omits the root conflict for `(False, 0, True)`, so dropping root conflicts passed.

4. **[pre-existing]** `test_contract.py:80` — Copying only a number cannot reveal mutable aliases. Removing the copy's clone passed the old suite. No collected test exercises move. Ignoring moves, accepting leading-zero indexes or malformed escapes, and equating booleans with numbers in patch tests each passed all 19.

5. **[pre-existing]** `test_contract.py:95` — The only nested conflict comes last and no key contains a tilde. Ordering conflicts by depth or omitting tilde escaping passed the old suite.

6. **[pre-existing]** `test_contract.py:177` — The mixed-form case supplies only `left` alongside `parent`. Rejecting only that combination passed the old suite. At line 197, checking only for nonempty error text let a generic `HistoryError('oops')` with no chained cause pass all 19.

7. **[pre-existing]** `test_contract.py:209` — Converting the reversed transactions to plain `list` loses the subclass under test. Rejecting transaction-list subclasses passed the old suite. The new subclass test catches it.

8. **[pre-existing]** `test_contract.py:165` — The merge cases miss one-sided changes where left equals base and right differs. Returning base instead of right passed the old suite. It also accepted using identity for left/right equality, which would report a false conflict for two independently allocated equal arrays differing from base.