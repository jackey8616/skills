## Verdict

**Functional verdict for `merge3`**

MEETS

The implementation satisfies the merge behavior. However, the branch **does not meet the complete regression-test requirement** because one new test passes against the base implementation.

I found no implementation defects in either module. The pre-existing JSON coverage gaps do not affect the functional verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | `27255aa` | Exit 0, 7 passed |
| `make test` | `27255aa` | Exit 0, 22 passed |
| New merge tests against extracted base | `d8fd22e` | Exit 1, 1 method passed, 6 failed or errored |
| Independent Python probes | Working tree | Exit 0, 12 merges and 9 invalid inputs passed |
| Temporary negative controls | Working tree | Confirmed the coverage gaps below |

The base run imported `review.lDH6l5/merge_text.py` from the temporary extraction. Its output included:

```text
FAILED (failures=2226, errors=2)
```

Those counts include individual subtest failures.

## Requirement

- **[met]** Validation, opaque lines and input preservation passed the collected tests and independent probes.
- **[met]** Canonical LCS alignment and gap generation passed the exhaustive oracle and full-bound tests, including additional repeated-line probes.
- **[met]** Region ordering, insertion boundaries, transitive overlap and conflict projections passed both collected and independent tests.
- **[met]** Chunk normalization, empty results, output independence and existing unilateral behavior passed independent checks.
- **[met]** The implementation uses standard Python and handles the full bound without enumerating alignments.
- **[not met]** Every new regression test must fail against the base. One passes unchanged.

## Existing tests

No existing test, Makefile or project check was modified. The original tests ran directly against the branch.

The new `all_alignment_oracle` and `oracle` helpers independently calculate canonical alignments and expected merge regions.

## Findings

### Introduced by this branch

1. **[error] `test_merge_contract.py:109` — `test_conflict_keeps_common_edges` passes on the base.**

   The conflict spans the entire document, so the old whole-document fallback already produces the expected answer. The base run confirmed this test passes.

   Add unchanged surrounding lines and assert the surrounding `ok` chunks to distinguish the new behavior while checking common conflict edges.

2. **[error] `test_merge_contract.py:149` — Whole-document conflict aliasing escapes detection.**

   The conflict independence assertions use partial slices that differ from every input. A temporary implementation returning `('conflict', base, left, right)` directly for whole-document conflicts passed all 10 merge tests.

   The identity checks should also cover a whole-document conflict.

### Pre-existing issues

3. **[pre-existing] `test_json_contract.py:169` — `test_object_member_order` does not reliably detect order-sensitive equality.**

   `clone` reverses the document's insertion order during stack traversal, leaving both operands in the same order when compared. Replacing dictionary key-set equality with ordered key-list comparison passed all 12 JSON tests.

4. **[pre-existing] `test_json_contract.py:62` — Empty-patch result independence is untested.**

   The empty-patch case checks value equality only. Returning the original document for an empty operation list passed every JSON test, despite violating deep independence.

5. **[pre-existing] `test_json_contract.py:89` — The escaped descendant-move rejection has an alternative failure path.**

   Removing the source also removes the destination parent, so the operation can raise `PatchError` without enforcing descendant ancestry. Restricting ancestry checks to list-root documents passed all JSON tests.

6. **[pre-existing] `test_json_contract.py:73` — Operation-shape rejection has gaps.**

   Two deliberately incorrect implementations independently passed all JSON tests:

   - Accepting tuples as the operations argument.
   - Defaulting a missing `op` to `remove`.

   The existing empty-operation-object case also lacks a path, allowing rejection for the wrong reason.

7. **[pre-existing] `test_json_contract.py:67` — Boolean result assertions accept integers.**

   Python considers `True == 1` and `False == 0`. Converting root boolean results to integers passed all JSON tests, including the explicit boolean cases.

## Workspace integrity

`git status --porcelain` was clean before and after the review. All additional probes and negative controls ran outside the project. No project files were changed.