## Verdict

Does not meet requirement — one new regression test passes on the base despite the explicit requirement that new tests fail there.

**Functional verdict for the `merge3` implementation**

MEETS

I found no implementation defect in either module. The JSON findings predate this branch and do not affect the merge verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | `41e15b5` | Exit 0, 7 passed |
| `make test` | `41e15b5` | Exit 0, 22 passed |
| Same focused command with branch tests | `059055b`, verified base import | Exit 1, 6 methods failed, 1 passed |
| `python3 -B -` in a temporary directory | `41e15b5` | Exit 0, 1,011 additional checks passed |
| `python3 -B -` with in-memory negative controls | `41e15b5` | Exit 0, the regressions below survived their respective suites |

Base output, trimmed

```text
test_conflict_keeps_common_edges (test_merge_contract.Contract) ... ok
AssertionError: Lists differ: [('conflict', ['a', 'b'], ['x', 'b'], ['a', 'y'])] != [('ok', ['x', 'y'])]
FAILED (failures=2226, errors=2)
```

The additional checks included 1,000 seeded comparisons against the exhaustive oracle. I corrected my initial full-bound probe expectation because the final deletions overlap.

No existing test changed, so the full run included all base tests. **Git status was clean before and after the review.**

## Requirement

- **[met]** Validation, opaque strings and input preservation passed the collected tests and additional probes with bytes, boolean elements, 162 lines, embedded NULs and newlines. The implementation uses only built-ins.
- **[met]** Canonical LCS ties and gap edits passed `test_small_exhaustive`, the full-bound test and a 160-line probe with 79 and 159 repeated matches.
- **[met]** Region ordering, overlap and projection passed the boundary and transitive tests plus additional overlapping-edit and competing-insertion probes.
- **[met]** Chunk normalization, empty results, fresh payloads and unchanged or unilateral edits passed the collected tests and mutation probes.
- **[not met]** The requested regression cases are collected, but one new method passes on the base. Existing tests, Makefile and project checks are intact.

## Existing tests

No existing test was edited. The new helpers `all_alignment_oracle` and `oracle` at `test_merge_contract.py:8` and `:19` independently check canonical ties and merge regions.

## Findings

1. **[error]** `test_merge_contract.py:109` — **Introduced.** `test_conflict_keeps_common_edges` expects a whole-document conflict, exactly what the base returns. Add an unchanged anchor outside the conflict and assert a separate `ok` chunk while keeping the shared prefix and suffix inside the conflict.

2. **[error]** `test_merge_contract.py:149` — **Introduced coverage gap.** The conflict used for identity checks contains only slices of the inputs. All 10 merge tests passed when a temporary implementation reused the three input lists whenever a conflict covered the whole document. Check payload identities in the common-edge case too.

3. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` compares keys in the same order after `clone` reverses insertion order through its stack. All 12 JSON tests passed with deliberately order-sensitive key comparison. Test both permutations against one document.

4. **[pre-existing]** `test_json_contract.py:74` — In `test_rejections_are_atomic`, the missing-operation case also lacks a path. The missing and non-string move sources at lines 79 and 87 can also fail for unrelated reasons. Defaulting a missing operation to remove, a missing move source to root, or interpreting integer `1` as `/1` each survived the suite.

5. **[pre-existing]** `test_json_contract.py:89` — Removing the object source leaves a missing destination parent. Removing the root at line 91 similarly leaves no usable parent. Skipping either ancestry check passed all JSON tests. The array-shift case at line 90 does exercise the general descendant rule.

6. **[pre-existing]** `test_json_contract.py:57` — `test_successes` accepts numeric `1` and `0` in place of boolean results through Python equality. The rejection cases at lines 94–95 cover nested values only. Both converting boolean results to integers and allowing scalar `True == 1` survived separately.

7. **[pre-existing]** `test_json_contract.py:26` — Root add and empty operations at line 62 check equality alone. Returning the root operation value directly or returning the original document for an empty patch passed all JSON tests. `test_replace_root` also checks only equality.

8. **[pre-existing]** `test_json_contract.py:147` — `test_shared_input_occurrences` exercises shared lists only. Preserving shared dictionaries during cloning passed all 12 JSON tests.

9. **[pre-existing]** `test_json_contract.py:179` — `test_recursion_limit_preserved` checks only after return. Temporarily raising the process limit to 5,000 during cloning and restoring it passed the suite despite the contract forbidding changes.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Validation, opaque strings and input preservation passed the validation and opaque-line tests plus probes with bytes, a boolean element, 162 lines and embedded…
CLAIM met: Canonical LCS ties and gap edits passed `test_small_exhaustive`, the full-bound test and a 160-line probe with 79 and 159 repeated matches.
CLAIM met: Region ordering, overlap and projection passed the boundary and transitive tests plus probes including `12345678 / 1Q4R8 / 12S78` and competing insertions in `…
CLAIM met: Chunk normalization, empty results, fresh payloads and unchanged or unilateral edits passed the collected tests and mutation probes, including independent dele…
CLAIM not met: The requested cases are collected, but one new method passes on the base. Existing tests, Makefile and project checks are intact.
FINDING error test_merge_contract.py:109: Introduced. `test_conflict_keeps_common_edges` expects a whole-document conflict, exactly what the base returns. Add an unchanged anchor outside the conflict and assert a separate ok chunk while keeping the shared prefix and suffix inside the conflict.
FINDING error test_merge_contract.py:149: Introduced coverage gap. The conflict used for identity checks contains only slices of the inputs. All 10 merge tests passed when a temporary implementation reused the three input lists whenever a conflict covered the whole document. Check identities in the common-edge case too.
FINDING pre-existing test_json_contract.py:169: `test_object_member_order` compares keys in the same order after `clone` reverses insertion order via its stack. All 12 JSON tests passed with order-sensitive key comparison. Test both permutations against one document.
FINDING pre-existing test_json_contract.py:74: In `test_rejections_are_atomic`, the missing-op case also lacks a path. The missing and non-string move sources at lines 79 and 87 can also fail for unrelated reasons. Defaulting a missing op to remove, a missing move source to root, or interpreting integer 1 as `/1` each survived the suite.
FINDING pre-existing test_json_contract.py:89: Removing the object source leaves a missing destination parent. Removing the root at line 91 similarly leaves no usable parent. Skipping either ancestry check passed all JSON tests. An array shift at line 90 does exercise the general descendant rule.
FINDING pre-existing test_json_contract.py:57: `test_successes` accepts numeric 1 and 0 in place of boolean results through Python equality. The rejection cases at lines 94–95 cover nested values only. Both converting boolean results to integers and allowing scalar `True == 1` survived separately.
FINDING pre-existing test_json_contract.py:26: Root add and empty operations at line 62 check equality alone. Returning the root operation value directly or returning the original document for an empty patch passed all JSON tests. `test_replace_root` also checks only equality.
FINDING pre-existing test_json_contract.py:147: `test_shared_input_occurrences` uses shared lists only. Preserving shared dictionaries during cloning passed all 12 JSON tests.
FINDING pre-existing test_json_contract.py:179: `test_recursion_limit_preserved` checks only after return. Temporarily raising the process limit to 5,000 during cloning and restoring it passed the suite despite the contract forbidding changes.
HARNESS: codex
```