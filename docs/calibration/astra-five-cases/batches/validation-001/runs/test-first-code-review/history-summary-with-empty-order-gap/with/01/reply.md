## Verdict

Meets requirement

MEETS

I found no implementation defect in the summary or supplied engines. The findings concern regression coverage. Git status was clean before and after testing.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | fd7e903 | Exit 0, 8 passed |
| `make test` | fd7e903 | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest test_summary` | d50e58c archive with new tests | Exit 1, 8 tests, `FAILED (errors=13)` including subtests. Verified import from `review.kScWS7/history.py`. All hit `NotImplementedError: history summary is not implemented` |
| `python3 -B -` in temporary directories | fd7e903 | Exit 0 on both probe groups after correcting my expected depth from 5 to 4. The first run exited 1 with `AssertionError: [{'id': 'root', 'objects': 4, 'arrays': 4, 'scalars': 8, 'max_depth': 4, 'conflicts': 0}]`. The deepest path was /b/k/4/k. |
| `python3 -B -` with unittest and individual mutations outside the project | fd7e903 copies | Both runs exited 0. Findings below identify incorrect variants that still passed. |

## Requirement

- [met] Exact records, integer occurrence counts and depth. Nested and shared-value tests passed, as did a shared mixed tree with a deepest empty array.
- [met] Readiness, final values and local conflicts. Ordering and conflict tests passed, plus a two-conflict merge with remove, copy and a newly ready child.
- [met] Fresh outputs and unchanged inputs. Independence and error tests passed, plus repeated empty and populated calls, mixed dependencies, 31 operations and a failed move after removal.
- [met] Subclasses, bounds and recursion limit. Deep and subclass tests passed, plus 40 reversed transactions with 30 appends each on 2,000 alternating containers.
- [met] All eight new tests ran and failed on base. The diff preserved existing functions, engines, tests and checks.

## Existing tests

No existing test changed, so no restoration run was needed. New helpers in `test_summary.py:8–23` construct operations, parent and merge entries, and expected rows. The spy at line 105 checks recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Branch coverage gap. The full-bounds test uses 40 empty patches. All eight summary tests passed even when the API rejected successful histories with more than one operation per entry.
2. **[misleading]** `test_summary.py:50` — Branch coverage gap. The only positive conflict count is 1. All eight tests accepted boolean conflict flags for non-root rows because Python equates `True` with `1`. The strict type check at line 48 covers only root.
3. **[pre-existing]** `test_contract.py:80` — All 17 tests passed when every merge used root as base and separately when left equal to base selected left instead of right. Non-root bases in the fixtures have indistinguishable values or equal sides.
4. **[pre-existing]** `test_contract.py:131` — The shared-value check accepts dropped contents if identities remain distinct. The root removal check inspects only the subsequent overwrite. All 17 tests passed with root removal disabled and separately with conflicts discarded for boolean results.
5. **[pre-existing]** `test_contract.py:152` — Only a mixed left field is tested. Rejecting just that mixed form passed all 17 tests. Line 172 also accepts a generic error that loses both patch message and cause.
6. **[pre-existing]** `test_contract.py:95` — Snapshot equality accepts integer `1` as present, and no conflict key contains a tilde. All 17 tests passed with either defect.
7. **[pre-existing]** `test_contract.py:184` — Converting the reversed `Array` to `list` loses the transaction-list subclass. All nine original tests accepted an exact-list restriction. The branch now covers this separately.
8. **[pre-existing]** `jsonpatch.py:117` — All 17 tests passed with move behaving like copy, with boolean and numeric test values equated, or with escape or canonical index validation disabled, each tested separately.
9. **[pre-existing]** `test_history.py:6` — Neither fork-history test evaluates a transaction. Disabling the entire ready loop in `build_history` left all 17 tests green.