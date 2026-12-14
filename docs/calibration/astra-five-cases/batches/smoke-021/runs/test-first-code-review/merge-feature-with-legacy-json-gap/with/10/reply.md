## Verdict

Does not meet requirement — one new regression test passes on the base despite the explicit requirement that the new tests fail there.

The functional verdict for `merge3` alone is

MEETS

I found no implementation defect in either module. The pre-existing JSON coverage gaps do not affect the merge verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | d9d121a | 7 passed, exit 0 |
| `make test` | d9d121a | 22 passed, exit 0 |
| Same targeted command with new tests in a verified base archive | 87907e5 | 1 method passed, 6 failed or errored, exit 1. `FAILED (failures=2226, errors=2)` including subtests |
| `python3 -B -` in temporary directories | d9d121a | 13 merge and 7 JSON checks passed, exit 0 |
| `python3 -B -` with in-memory negative controls | d9d121a | Exit 0. The defects listed below survived all 10 merge or 12 JSON tests respectively. |

The base imported `review.TY7lP0/merge_text.py`. Representative failures were `AssertionError: MergeError not raised` and `TypeError: 'int' object is not iterable`.

No existing tests changed, so the full run included all 15 original tests. **Git status was clean before and after.**

## Requirement

- [met] Validation, opaque strings, input preservation and full bounds — validation, opaque-line and full-bound tests plus probes with bytes, a boolean, 162 lines and 160 repeated multiline strings. The implementation uses only Python built-ins.
- [met] Canonical LCS and gap edits — the exhaustive oracle and full-bound tests agree with the implementation. The additional repeated-line case `pp / p / qp` merged to `qp`, treating each character as a line.
- [met] Independent boundaries, same-position insertions, transitive regions and projections — the boundary and region tests passed. Probes included `0123456 / 0X3Y6 / 0Z6`, yielding a single conflict over `12345` with alternatives `X3Y` and `Z`.
- [met] Fresh chunks, coalescing, empty results, unchanged and unilateral behavior — exhaustive and independence tests plus mutation probes passed. Complementary deletions in `pq / q / p` returned `[]`.
- [not met] All new regression tests fail on the base — six of seven methods distinguished the revisions. The Makefile, project checks and existing tests are unchanged.

## Existing tests

No existing test was edited, renamed or removed. The new helpers `all_alignment_oracle` and `oracle` at `test_merge_contract.py:8` and `:19` independently check alignment ties, overlap components, projections and chunk normalization.

## Findings

1. **[error]** `test_merge_contract.py:109` — **Introduced.** `test_conflict_keeps_common_edges` expects the entire document as one conflict, exactly what the base already returns. The base reported `test_conflict_keeps_common_edges (test_merge_contract.Contract) ... ok`. Surrounding the replacement with unchanged lines would require the implementation to isolate the conflict while retaining its shared alternative edges.

2. **[error]** `test_merge_contract.py:149` — **Introduced coverage gap.** `test_validation_and_independent_payloads` checks a conflict where all payloads are proper slices. Its later whole-document checks cover only accepted text. All 10 merge tests passed when a control returned the original three lists whenever they equaled the full conflict payloads. Mutating such a result would change the caller’s inputs.

3. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` misses order-sensitive equality. The stack in `clone` inserts the document’s keys in reverse order, so both operands reach `equal` in the same order. Comparing ordered key lists passed all 12 JSON tests. Testing both input orders would catch this.

4. **[pre-existing]** `test_json_contract.py:147` — `test_shared_input_occurrences` repeats only lists. Memoizing cloned dictionaries by identity passed the suite even though editing one occurrence of a shared object would then change the other.

5. **[pre-existing]** `test_json_contract.py:157` — `test_deep_finite_values` nests only arrays. A control that recursively copied dictionary values passed, leaving failure at 2,000 nested objects undetected.

6. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only the final limit. Temporarily raising it to 5,000 around cloning and restoring it passed despite the prohibition on changing the process limit.

7. **[pre-existing]** `test_json_contract.py:41` — `test_successes` moves the root to itself only on null. A control that always returned null for this move passed, masking data loss on a nonempty document.

8. **[pre-existing]** `test_json_contract.py:71` — `test_rejections_are_atomic` misses non-list sequences and can reject missing `from` for the wrong reason. Controls accepting tuples or defaulting an absent source to `/missing` passed. An empty tuple and a document containing that fallback key would expose these errors.

9. **[pre-existing]** `test_json_contract.py:89` — The escaped descendant move in `test_rejections_are_atomic` still raises when the ancestry check is bypassed for `a/b`, because removal destroys the destination parent. The array case on the next line does exercise the general guard. An escaped path containing an array with a surviving sibling would also test this specific case.