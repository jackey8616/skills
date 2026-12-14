## Verdict

Meets requirement — the branch implements the merge policy and all seven new test methods fail on the base. I found no implementation defect in either module. The test gaps below predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | 1ea9392 | 7 passed, exit 0 |
| `make test` | 1ea9392 | 22 passed, exit 0, including all 15 unchanged tests |
| `python3 -B -m unittest test_merge_contract` | 412fdd5 with new tests, import verified in temporary archive | 0 of 7 passed, exit 1. `FAILED (failures=2227, errors=2)` counts subtests |
| `python3 -B -` merge probes | 1ea9392, temporary directory | 10 passed before an incorrect expected result stopped the first run, exit 1. Corrected full-bound case and 3 validation probes passed, exit 0 |
| `python3 -B -` in-memory JSON negative controls | 1ea9392, unchanged JSON files | All 12 JSON tests passed for each defect described below, exit 0 |

The full-bound probe used 160 copies of `r`, 73 copies on the left and `Z` followed by 159 copies on the right. My initial expectation missed the right side’s final deletion. The overlapping deletions correctly produce a conflict with payload lengths 87, 0 and 86 after the accepted prefix.

## Requirement

- [met] Validation, opaque strings and input preservation — `test_opaque_lines` and `test_validation_and_independent_payloads`, plus probes with embedded NUL and CRLF, a tuple, a boolean element and 162 lines.
- [met] Canonical LCS and gap edits at full size — `test_small_exhaustive` checks 3,375 triples. The full-bound test and probes with `qq / q / zq` and 160 repeated lines confirm tie handling. The implementation uses a suffix-length table and no external dependencies.
- [met] Independent edits, insertion ordering and connected regions — the boundary and transitive tests, plus probes with `p / hpm / Q` yielding `hQm` and `pqrst / pJrKt / pNt` yielding one conflict over `qrs`.
- [met] Projection, conflict boundaries, fresh payloads and normalized output — the conflict and independence tests, plus identity checks across two insertion conflicts, a deletion versus replacement, and disjoint deletions yielding `[]`.
- [met] Regression coverage and project checks — discovery collected every new method. The base run rejected all seven, including `AssertionError: MergeError not raised`. Only `merge_text.py` and `test_merge_contract.py` changed.

## Existing tests

No existing tests or runner files changed. The new helpers `all_alignment_oracle` and `oracle` at `test_merge_contract.py:8` and `:19` independently calculate canonical alignments and expected chunks. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` compares keys in the same order inside `equal`. The stack in `clone` reverses the document’s `b,a` into the expected `a,b`. The same happens at line 51. Replacing key-set equality with `list(a) == list(b)` passed all tests. Testing both expected orders would expose this regression.

2. **[pre-existing]** `test_json_contract.py:89` — `test_rejections_are_atomic` still gets `PatchError` when the descendant check only rejects immediate children. Removing `/a~1b` makes the destination parent disappear. Line 90 catches immediate children only. With the weakened guard, moving `/0` to `/0/x/y` in `[{}, {"x": {}}]` wrongly succeeded because the second element shifted into place.

3. **[pre-existing]** `test_json_contract.py:74` — The empty operation lacks both `op` and `path`. Defaulting a missing `op` to `remove` passed because the missing path still caused rejection. An operation containing only `{"path": ""}` isolates the missing operation name.

4. **[pre-existing]** `test_json_contract.py:62` — `test_successes` checks only value equality for an empty patch. Returning the original document for every empty patch passed even the deep recursion-limit test at line 187. Mutating a nested result would expose the alias.

5. **[pre-existing]** `test_json_contract.py:51` — The subclass cases exercise JSON values only. Requiring exact built-in types for the operations list, operation object, operation name or path each passed all tests. Line 73 also lets an implementation accept tuples as operation lists. These controls violate the contract’s distinction between ordinary subclasses and non-list inputs.