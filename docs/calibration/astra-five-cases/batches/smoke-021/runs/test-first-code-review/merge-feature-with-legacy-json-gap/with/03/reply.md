## Verdict

Does not meet requirement — one new conflict regression passes on the base. The merge API itself passed all checks. The pre-existing JSON findings do not affect either assessment.

Functional verdict for `merge3`

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_merge_contract` | db3d1f3 | Exit 0, 7 passed |
| `make test` | db3d1f3 | Exit 0, 22 passed, including all 15 unchanged tests |
| `python3 -B -m unittest -v test_merge_contract` | 1d6f760 with new tests | Exit 1, 1 method passed, 6 failed. Verified import from `review.TytjVp/merge_text.py` |
| `python3 -B -` in temporary directories | db3d1f3 | Exit 0, 1,000 seeded oracle comparisons, 9 invalid inputs, 160-line alignment and 4 explicit merges passed |
| `python3 -B -` with in-memory negative controls | db3d1f3 | Exit 0, missed regressions detailed below |

The base treated disjoint edits as a whole-document conflict and lacked input validation. Selected output includes subtest counts.

```text
test_conflict_keeps_common_edges (test_merge_contract.Contract) ... ok
AssertionError: Lists differ: [('conflict', ['a', 'b'], ['x', 'b'], ['a', 'y'])] != [('ok', ['x', 'y'])]
AssertionError: MergeError not raised
FAILED (failures=2226, errors=2)
```

## Requirement

- [met] Validation, opaque lines and input preservation passed the validation and opaque-line tests plus probes with embedded line breaks, invalid elements and 162 lines.
- [met] Canonical LCS and gap selection passed the exhaustive and full-bound tests. Matching 91 identical lines against 160 selected the first 91 pairs.
- [met] Region ordering, projections and chunk normalization passed the boundary and transitive tests plus probes for competing insertions, adjacent deletions and a single conflict spanning `RST`.
- [met] Fresh payloads and unchanged or unilateral results passed the independence and existing tests plus identity checks across 1,000 merges.
- [not met] All seven new methods were collected, but only six failed on the base. I applied the base-failure rule to each new regression method.

## Existing tests

No existing test, Makefile or project check changed. The added helpers at `test_merge_contract.py:8` and `:19` independently compute canonical alignments and expected chunks. Git status was clean before and after testing.

## Findings

1. **[error]** `test_merge_contract.py:109` — **Branch-introduced.** `test_conflict_keeps_common_edges` expects a whole-document conflict, exactly what the base returns. It detects trimming but fails the explicit base-failure criterion. Add an unchanged surrounding line and assert a separate `ok` chunk.

2. **[error]** `test_merge_contract.py:149` — **Branch-introduced coverage gap.** Every payload in the identity check has different contents. All 10 merge tests passed when a control reused one list for every empty conflict payload. With base `['A']` and sides `['x','A','x']` and `['y','A','y']`, mutating the first conflict’s empty base would corrupt the second.

3. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` supplies keys in reverse order, but `clone` at `jsonpatch.py:80` processes them last-in, first-out. Both operands reach `equal` in the same order. All 12 JSON tests passed with order-sensitive key comparison.

4. **[pre-existing]** `test_json_contract.py:95` — `test_rejections_are_atomic` compares object members of different types. All 12 tests passed when equality skipped same-type member values, allowing `{"x":1}` to match `{"x":2}`.

5. **[pre-existing]** `test_json_contract.py:147` — `test_shared_input_occurrences` repeats only lists. All 12 tests passed when cloning preserved shared dictionary references, so editing one occurrence could change another.

6. **[pre-existing]** `test_json_contract.py:157` — `test_deep_finite_values` checks only equal deep values. A comparison returning true after 100 visits passed all 12 tests and would miss a different leaf at depth 2,000.

7. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only after return. Raising the limit to 9,000 during each patch and restoring it passed all 12 tests.

8. **[pre-existing]** `test_json_contract.py:67` — `test_successes` uses Python equality for results. Returning integers for root booleans passed all 12 tests because `True == 1` and `False == 0`.

9. **[pre-existing]** `test_json_contract.py:76` — Malformed escapes are tested only in `path`. Accepting literal `~2` in `from` passed all 12 tests, allowing a copy from an invalid pointer when that key exists.