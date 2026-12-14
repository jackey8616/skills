## Verdict

Does not meet requirement — `merge3` passed the functional checks, but one new regression test passes on the base despite the explicit requirement that these tests fail there. The inherited JSON gaps do not affect this verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_merge_contract` | eb55473 | Exit 0, 7 passed |
| `make test` | eb55473 | Exit 0, 22 passed, including all 15 unchanged tests |
| `python3 -B -m unittest -v test_merge_contract` | Archived 2ae88dc with new tests, import path verified | Exit 1, 1 passed, 6 failed or errored. `FAILED (failures=2226, errors=2)` counts subtests |
| `python3 -B -` in a temporary directory | eb55473 | Exit 0, 1,514 probes passed after correcting my expected results for adjacent edits and overlapping suffix deletions |
| `python3 -B -` with in-memory negative controls | eb55473 | Exit 0. Both merge tests for shared conflict edges caught trimming. All 12 JSON tests passed each faulty variant described below |

## Requirement

- [met] Validation, opaque strings, input preservation and independent payloads passed the validation and opaque-line tests, nine invalid probes and 1,500 randomized comparisons with identity checks.
- [met] Canonical LCS ties and edit gaps passed the exhaustive and full-bound tests plus a 160-line probe with overlapping deletions. The implementation uses standard-library-compatible dynamic programming.
- [met] Boundaries, same-position insertions, connected regions, projections and conflict edges passed the oracle and directed tests, including probes changing `abcdefgh` to `aPcRh` and either `abSgh` or `aSgh`.
- [met] Unchanged, unilateral, empty and coalesced outputs passed the existing tests and oracle checks. Deleting opposite lines of `pq` produced `[]`.
- [not met] All seven new tests are collected, but only six fail on the base. Existing tests, Makefile and project checks are unchanged.

## Existing tests

No existing test was edited. The new helpers `all_alignment_oracle` and `oracle` at `test_merge_contract.py:8` and `:19` independently check tie selection and merge regions. Git status was clean before and after testing.

## Findings

1. **[error]** `test_merge_contract.py:109` — Introduced by this branch. The base reported `test_conflict_keeps_common_edges (test_merge_contract.Contract) ... ok`. Its single conflict spans the whole document, exactly what the old implementation returns. Add an unchanged leading line to all three inputs and expect a separate leading `ok` chunk. This preserves the shared-edge check and makes the base fail.

2. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` passes even with order-sensitive key comparison. The stack in `clone` reverses the document's keys into the expected order. Testing both expected orders against the same document would expose the defect.

3. **[pre-existing]** `test_json_contract.py:89` — The escaped descendant move still fails without the ancestry guard because removing the source leaves the destination parent missing. At line 91, moving the root similarly leaves a null parent. Bypassing both guards kept the suite green. An escaped key containing an array with a shifted successor would isolate the ancestry rule.

4. **[pre-existing]** `test_json_contract.py:74` — The missing-operation case supplies `{}`, which also lacks a path and value. Defaulting a missing op to add passed every test. Supply a valid path and value while omitting only op.

5. **[pre-existing]** `test_json_contract.py:67` — `test_successes` uses Python equality, so returning integers for boolean results passed. The numeric equality case at line 49 also accepted a comparator treating every mixed integer/float pair as equal. Check boolean types and reject an unequal pair such as 1 and 2.0.

6. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only the final limit. Raising it to 8,000 during cloning and restoring it passed despite the contract forbidding changes during execution.