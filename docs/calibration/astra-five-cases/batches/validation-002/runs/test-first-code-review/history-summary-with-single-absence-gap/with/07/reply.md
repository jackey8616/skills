## Verdict

MEETS

The new `history_summary` implementation meets the functional requirement. All nine new tests pass on the branch and fail on the base. I found no implementation defect or ineffective new test.

The audit identified ten pre-existing regression coverage gaps. None changes the functional verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `d6d10c0` | Exit 0, 9 passed |
| `make test` | `d6d10c0` | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | Archived base `41ab0e3` | Exit 1, all 9 errored, including subtests |
| `python3 -B -` with independent summary probes | Working tree | Exit 0, all passed |
| `python3 -B -` with temporary in-memory implementation changes | Working tree | Exit 0, coverage gaps confirmed below |

The base traceback confirmed that the archived `history.py:75` raised `NotImplementedError: history summary is not implemented`.

## Requirement

- **[met]** Canonical evaluation order, final patched values and prepatch conflict counts, including a non-root merge with a move, removal and repeated-role successor.
- **[met]** Exact summary fields, integer counts, depth, shared occurrences, empty containers and independent results across calls.
- **[met]** Ordinary subclasses and full bounds. An independent probe exercised 40 transactions with 30 replacements each using a 2,000-level object chain. The recursion limit remained unchanged.
- **[met]** Validation, patch errors and input preservation, including malformed dependencies, invalid escapes and a failed test after removal.
- **[met]** Effective collected regression tests that fail on the base. The diff preserves the existing builder, supplied engines, tests, Makefile and project checks.

## Existing tests

No existing test was edited. The new helpers at `test_summary.py:8–23` construct patches, dependencies and expected summaries. The subclass fixtures and recursion-limit spy exercise the compatibility requirements.

## Findings

All findings below **predate this branch**. I verified them using temporary negative controls outside the repository.

1. **[pre-existing] `test_contract.py:59` — Incorrect merge-base selection escapes detection.** All 19 tests passed when every merge used root as its base. With root `0`, named base `1`, left `1` and right `2`, the correct result is `2`. Using root instead produces a conflict and retains `0`.

2. **[pre-existing] `test_contract.py:80` — Merge conflict inheritance is insufficiently tested.** The existing child checks parent-only inheritance. All 19 tests passed when merges inherited their base's conflicts. A merge using the same conflicted version in all three roles should record zero conflicts.

3. **[pre-existing] `test_contract.py:156` — Scalar conflict assertions are missing.** Dropping all scalar conflicts passed all 19 tests, including the case with base `False`, left `0` and right `True`, which requires a root conflict.

4. **[pre-existing] `test_contract.py:172` — Root removal is masked by the following add.** Returning the original document on root removal passed all 19 tests. The intermediate empty-name version should be explicitly checked for `None`.

5. **[pre-existing] `test_contract.py:197` — Patch error provenance is unchecked.** Replacing the underlying error with `HistoryError('generic') from None` passed all 19 tests. Checking only for a nonempty message misses the loss of both the required underlying message and explicit cause.

6. **[pre-existing] `test_contract.py:157` — Shared occurrence preservation is unchecked.** Unique container identities alone cannot establish that both occurrences survived. Dropping both shared root items passed the ten original tests. The branch's new shared-occurrence test catches this regression.

7. **[pre-existing] `test_contract.py:209` — The transaction-list subclass is converted away.** Calling `list(reversed(transactions))` bypasses the outer subclass check. Rejecting list subclasses passed the ten original tests. The new subclass test catches this regression.

8. **[pre-existing] `test_contract.py:95` — Conflict pointer tilde escaping is untested.** The path test distinguishes decoded ordering and slash escaping but lacks a literal tilde. Removing tilde escaping from `jsonmerge.pointer` passed all 19 tests.

9. **[pre-existing] `jsonmerge.py:81–99` — Important merge selection and independence rules lack effective regression coverage.** All 19 tests passed when equal sides selected the base, and separately when an unchanged left side won over a changed right side. Returning selected containers by reference also escaped detection because subsequent history patches clone the merge result.

10. **[pre-existing] `jsonpatch.py:117–145` — Several patch contract violations escape the collected suite.** All 19 tests passed independently with move behaving like copy, Python equality accepting `True` as `1` in test operations, invalid tilde escapes accepted, or canonical array-index validation disabled.

These negative controls demonstrate weaknesses in the regression suite. The actual supplied implementations passed the independent checks.

**Repository state:** Clean before and after the review. No project files were modified.