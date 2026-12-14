## Verdict

MEETS

The branch meets the new merge requirement. All seven new test methods fail on the base implementation and pass on the branch. I found no implementation defect in either API.

The audit identified six pre-existing JSON regression-test weaknesses and one additional merge coverage limitation. These do not change the functional verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | `b42a6f6` | Exit 0, 7/7 passed |
| `make test` | `b42a6f6` | Exit 0, 22/22 passed |
| New merge tests against archived base | `a3f2a71` | Exit 1, 0/7 passed |
| `python3 -B -` with additional probes | Working tree | Exit 0, 500 oracle comparisons, nine invalid inputs and seven explicit checks passed |
| `python3 -B -` with in-memory negative controls | Working tree | Exit 0, confirmed the coverage weaknesses below |

The base run reported `FAILED (failures=2227, errors=2)`, including `AssertionError: MergeError not raised`. The high count reflects individual subtests.

`git status --porcelain` was empty before and after testing. The project remains unchanged.

## Requirement

- **[met] Validation, opaque lines and input preservation.** Validation tests and additional invalid-input probes passed.
- **[met] Canonical LCS alignment and gap generation.** Exhaustive comparisons and full-bound tests passed, including 160 alternating lines shifted by one. The implementation uses a polynomial-size dynamic programming table.
- **[met] Region ordering, overlap and projection.** Boundary, transitive overlap and conflict tests passed, alongside additional interior-insertion and connected-region probes.
- **[met] Payload independence, coalescing, empty results and compatibility.** The collected tests and additional identity checks passed.
- **[met] Effective collected regressions and unchanged project checks.** All seven new test methods fail on the base. All 15 existing tests remain collected and pass.

## Existing tests

No existing tests, runner or project checks changed. The new helpers at `test_merge_contract.py:8` and `test_merge_contract.py:19` independently compute canonical alignments and expected merge regions.

## Findings

### Introduced by this branch

1. **Coverage limitation — `test_merge_contract.py:151`, `test_validation_and_independent_payloads`.** The conflict independence check uses a conflict surrounded by accepted text. All ten merge tests still passed when I simulated returning borrowed input lists exclusively for whole-document conflicts. Add a direct identity check for that case.

   The current implementation correctly copies all three conflict payloads at `merge_text.py:98`. The existing test exercises that same implementation path, so this is an additional coverage opportunity.

### Pre-existing

2. **Ineffective object-order regression — `test_json_contract.py:169`, `test_object_member_order`.** The document supplies keys in order `b,a`, but `clone` processes pending entries in reverse order. Both operands consequently reach `equal` in order `a,b`. Replacing object equality with order-sensitive key-list comparison still passed all 12 JSON tests. Exercise both expected key orders.

3. **Incomplete result-independence checks — `test_json_contract.py:62` and `:26`.** The empty-patch case checks equality only. Returning the original document for an empty patch passed the entire suite, violating result independence. The root-add case likewise passed when the implementation returned the operation value directly.

4. **Ineffective root-move regression — `test_json_contract.py:41`, `test_successes`.** Moving null from root to root cannot distinguish a correct no-op from discarding the document. An implementation returning null for every root-to-root move passed. A non-null document would expose this regression.

5. **Boolean result types are insufficiently checked — `test_json_contract.py:57–58`.** Python equality accepts integer `1` and `0` as equal to `True` and `False`. Converting boolean results to integers passed the entire JSON suite. Explicit type or identity assertions would detect the violation.

6. **Recursion-limit regression checks only the final state — `test_json_contract.py:179`, `test_recursion_limit_preserved`.** Temporarily raising the recursion limit to 8000 during cloning and restoring it afterward passed all tests. The contract prohibits changing the process recursion limit, including temporary changes.

7. **Escaped descendant rejection has an independent failure cause — `test_json_contract.py:89`, `test_rejections_are_atomic`.** Removing `/a~1b` already makes the destination parent disappear. Skipping the descendant check for escaped sources still passed every JSON test. An array beneath an escaped key with another element that shifts into the removed slot would isolate the ancestry rule.

All six JSON findings predate this branch. The current JSON implementation correctly handles the examined behaviors, but its regression suite would allow the demonstrated defects to return.