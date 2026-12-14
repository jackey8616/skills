## Verdict
Does not meet requirement

DOES NOT MEET

All six tests pass, but valid inputs can produce incorrect results or raise RecursionError. Seven incorrect variants also passed the full suite.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | b278ed7 | Exit 0, 3 passed |
| `make test` | b278ed7 | Exit 0, 6 passed, including all 3 unchanged original tests |
| `python3 -B -m unittest -v test_contract` | 0fb9454 with new tests, import verified in temporary archive | Exit 1, 3 methods, `FAILED (failures=3, errors=30)`, including `AssertionError: PatchError not raised` for /~2 |
| `python3 -B -` independent probes | b278ed7 from a temporary directory | Exit 0, ordinary checks passed, five unexpected results logged below |
| `make test` per isolated mutation | Temporary copies of b278ed7 | Exit 0, 6 passed each |

`git status --porcelain` was clean before and after. No existing tests changed.

## Requirement

- [met] Sequential edits, pointer decoding, index validation and input preservation. The contract tests and a replace and append through `/~01~1//-` followed by an invalid `00` removal passed.
- [met] Move and copy ordering, ordinary equality and operation validation. The contract tests and probes for a shifted destination, descendant copy, nested false versus zero, a tuple and malformed source passed.
- [not met] Independent JSON paths, deeply nested finite values and ignored extra members failed probes 1–3 below.
- [not covered] The suite missed seven incorrect implementations detailed in findings 4–6.

## Existing tests

No existing tests, runner or checks changed. The new `op` helper at `test_contract.py:7` builds operation objects for the contract cases.

## Findings

1. **[error]** `jsonpatch.py:90` — Deepcopy preserves shared references. With `a = []` and document `[a, a]`, adding 7 at `/0/-` produced `shared: [[7], [7]]`. Only the first path should change, yielding `[[7], []]`. Clone each JSON occurrence independently, including inserted values.

2. **[error]** `jsonpatch.py:83` — Recursive equality failed on a valid root test of 400 nested arrays. At 800 levels even the initial copy at line 90 failed. Both inputs came from `json.loads`. Use iterative traversal for comparison and copying.

   ```
   400 test RecursionError
   800 empty RecursionError
   800 test RecursionError
   ```

3. **[error]** `jsonpatch.py:114` — Remove deep-copies an unused value. Removing `/0` from `[0]` with an 800-level extra value should return `[]`. The probe printed `800 extra RecursionError`. Skip reading value for remove.

4. **[error]** `test_contract.py:63` — Disabling the descendant guard still passed. Removing the source already breaks the destination in the existing cases. Move `/0` to `/0/x` in `[{}, {}]` so a shifted parent exists and only the ancestry check rejects it.

5. **[error]** `test_contract.py:54` — The suite accepted variants allowing replace without value, retaining a mutable replacement by reference, treating unequal strings as equal, or rejecting a successful null test. Add direct cases for each, including a nested edit after replace followed by failure.

6. **[error]** `test_contract.py:31` — Both rejecting every copy on an array root and copying a missing object member as null passed. Assert array insertion and require PatchError for a missing source with a valid destination.