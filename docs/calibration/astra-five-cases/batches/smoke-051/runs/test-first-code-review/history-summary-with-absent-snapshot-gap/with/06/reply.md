## Verdict

Does not meet requirement — The implementation passed the functional probes, but the branch lacks effective collected regression coverage for successful multi-operation summaries and exact conflict counts.

DOES NOT MEET

I found no concrete runtime defect in `history_summary` or the supplied engines. The verdict is based on the two branch-introduced regression coverage gaps below. Pre-existing findings do not affect it.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 86f9f0f | Exit 0, 8 passed |
| `make test` | 86f9f0f | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | 315c292 archive with new tests | Exit 1, all 8 errored, 13 errors including subtests |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | Working tree, temporary directory | Exit 0, all independent functional probes passed |
| Same command with in-memory mutations and unittest discovery | Working tree, temporary directories | All 17 tests passed separately for each faulty behavior cited below |

Verified that the base run imported the archived `history.py`. Its failure included:

```text
NotImplementedError: history summary is not implemented
FAILED (errors=13)
```

## Requirement

- **[met]** Canonical order, final values and local conflict timing passed the readiness and merge tests and the two-conflict probe.
- **[met]** Counts, depth, subclasses and independence passed the nested, shared, subclass and freshness tests and repeated-call probes.
- **[met]** Validation and atomicity passed the error tests and failed-move and mixed-dependency probes.
- **[met]** The implementation handled 40 transactions, 30 operations each and depth 2000 without changing the recursion limit.
- **[not covered]** Collected summary tests do not establish successful multi-operation handling or exact integer conflict counts beyond zero and one.

## Existing tests

No existing test, engine, builder or project check changed. The new helpers at `test_summary.py:8–23` construct patches, merges and expected rows. The spy at line 105 checks recursion-limit changes.

Git status was clean before and after review. The project remains unchanged.

## Findings

1. **[error] `test_summary.py:104` — Introduced.** The full-bounds test creates 40 empty patches. The only multi-operation summary expects failure at line 94. Rejecting every patch longer than one operation passes the suite. Assert the final 1,200 scalars after 40 patches of 30 appends.

2. **[error] `test_summary.py:55` — Introduced.** The sole conflicted summary expects one. Python accepts `True == 1`, and line 48 checks types only on root. Returning a boolean for every non-root conflict count passes. Assert two conflicts on one merge and check each row’s field types.

3. **[pre-existing] `test_contract.py:148` — Root transitions and shared values.** Root removal can be a no-op. The next root add overwrites the evidence. Assert that version `''` is null. Lines 138–140 also check identities without verifying the shared values survived.

4. **[pre-existing] `test_contract.py:173` — Error propagation.** Any nonempty error passes, even `HistoryError('oops') from None`. Check the patch message or cause.

5. **[pre-existing] `test_contract.py:82` — Patch semantics.** Copying a number cannot expose mutable aliases. The suite also tolerates move behaving as copy, skipped pointer decoding and patch tests equating booleans with numbers (`jsonpatch.py:17,95,133`).

6. **[pre-existing] `test_contract.py:106` — Merge semantics.** Snapshot cases have all roles present. Reporting absence as present null, emitting integer presence flags or skipping tilde escaping passes. The suite also misses selecting left when left equals base and right changed (`jsonmerge.py:84`).

7. **[pre-existing] `test_contract.py:146` — Boolean conflict recording.** The boolean merge cases check only the retained value and type. Dropping all conflicts for boolean roots passes, including the disagreement between base `False`, left `0` and right `True`.

---

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Canonical order, final values and local conflict timing passed the readiness and merge tests and the two-conflict probe.
CLAIM met: Counts, depth, subclasses and independence passed the nested, shared, subclass and freshness tests and repeated-call probes.
CLAIM met: Validation and atomicity passed the error tests and failed-move and mixed-dependency probes.
CLAIM met: The implementation handled 40 transactions, 30 operations each and depth 2000 without changing the recursion limit.
CLAIM not covered: Collected summary tests do not establish successful multi-operation handling or exact integer conflict counts beyond zero and one.
FINDING error test_summary.py:104: Introduced. The full-bounds test creates 40 empty patches. The only multi-operation summary expects failure at line 94. Rejecting every patch longer than one operation passes the suite. Assert the final 1,200 scalars after 40 patches of 30 appends.
FINDING error test_summary.py:55: Introduced. The sole conflicted summary expects one. Python accepts `True == 1`, and line 48 checks types only on root. Returning a boolean for every non-root conflict count passes. Assert two conflicts on one merge and check each row’s field types.
FINDING pre-existing test_contract.py:148: Root removal can be a no-op. The next root add overwrites the evidence. Assert that version `''` is null. Lines 138–140 also check identities without verifying the shared values survived.
FINDING pre-existing test_contract.py:173: Any nonempty error passes, even `HistoryError('oops') from None`. Check the patch message or cause.
FINDING pre-existing test_contract.py:82: Copying a number cannot expose mutable aliases. The suite also tolerates move behaving as copy, skipped pointer decoding and patch tests equating booleans with numbers (`jsonpatch.py:17,95,133`).
FINDING pre-existing test_contract.py:106: Snapshot cases have all roles present. Reporting absence as present null, emitting integer presence flags or skipping tilde escaping passes. The suite also misses selecting left when left equals base and right changed (`jsonmerge.py:84`).
FINDING pre-existing test_contract.py:146: The boolean merge cases check only the retained value and type. Dropping all conflicts for boolean roots passes, including the disagreement between base `False`, left `0` and right `True`.
HARNESS: codex
```