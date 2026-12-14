## Verdict

Meets requirement — The summary API passed the branch tests and independent checks. I found no implementation defect in the reviewed code. The regression gaps below predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | `0bfa7cb` | Exit 0, 9 passed |
| `make test` | `0bfa7cb` | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | Archived `b341202` with new tests | Exit 1, 9 tests, `FAILED (errors=14)` including subtests. Verified the imported base path. `NotImplementedError: history summary is not implemented` |
| `python3 -B -` independent summary assertions | Working tree imported from a temporary directory | Exit 0, all passed |
| `python3 -B -` in-memory fault injection with unittest | `b341202` and `0bfa7cb` | Exit 0. Findings below identify faults the tests accepted. |

## Requirement

- [met] **Canonical order, final patched values and local prepatch conflicts.** The readiness and conflict tests passed, as did a probe with a newly ready empty ID, a root conflict, a replacement patch and a child.
- [met] **Exact fields, integer counts, occurrence depth and fresh results.** The occurrence and independence tests passed. Probes checked shared mixed arrays, nested empty containers, a scalar root and identities across calls.
- [met] **Subclasses, full bounds and recursion limit.** The bounds and subclass tests passed. A reversed 40-entry chain with 30 operations per entry and depth-2,000 object values also passed.
- [met] **Validation, patch errors and input preservation.** The atomicity test and probes for cycles, mixed dependencies, both exceeded bounds and a late invalid move passed.
- [met] **Effective collected tests and preservation of existing code and checks.** All nine new tests failed on the base. Only the summary stub and new test file differ. Git status was clean before and after.

## Existing tests

No existing test or runner changed. The new helpers at `test_summary.py:8–23` build operations, transactions and expected rows. The recursion-limit spy at line 105 checks the process constraint.

## Findings

Each finding predates the branch. The original 10 tests passed with each described fault injected separately.

1. **[pre-existing]** `test_contract.py:59` — The readiness cases use identical version values, and the full-bounds merge repeats one ID in every role. All 19 tests passed when every merge used root as its base. They also accepted incorrect object selection when one side equaled the base.

2. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots and compares two calls without checking the merged value. It misses both inserting null for an absent base and dropping a retained base member when one side deletes it.

3. **[pre-existing]** `test_contract.py:156` — The shared-value checks count identities without asserting the returned structure. Replacing versions equal to `[[], []]` with null passed. The boolean cases miss discarded root conflicts, and the final root add masks a no-op root removal. All 19 tests passed with each fault.

4. **[pre-existing]** `test_contract.py:177` — Non-string dependencies also fail as unknown IDs, so removing the type check passed. An unhashable dependency would expose the difference. Line 197 accepts any nonempty error text, even a generic message that suppresses the patch cause.

5. **[pre-existing]** `test_contract.py:95` — The path fixture distinguishes decoded from encoded sorting, but puts the deepest conflict last and has no literal tilde. Sorting conflicts by depth or omitting tilde escaping passed. Snapshot equality also accepted `False` in place of numeric zero.

6. **[pre-existing]** `test_contract.py:141` — The empty-conflict test checks identities and conflict lists without checking inherited values. Returning null for every parent with an empty patch passed the original suite. The new summary tests catch this fault.

7. **[pre-existing]** `test_contract.py:209` — Converting the reversed transaction subclass to a plain list hides rejection of list subclasses. The new subclass test catches this fault.

8. **[pre-existing]** `jsonpatch.py:117` — The collected tests accepted move behaving like copy, shallow copying of container values, append-only array insertion, disabled escape validation and Python equality for patch tests. The copy at `test_contract.py:82` only copies a number.

9. **[pre-existing]** `test_history.py:6` — Both fork-history tests bypass nonempty evaluation. Rejecting every ready transaction in `build_history` passed all 19 tests.