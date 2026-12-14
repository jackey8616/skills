## Verdict

Does not meet requirement — valid finite JSON can raise `RecursionError`, and the suite accepts several incorrect implementations.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | c0fe219 | Exit 0, 3 passed |
| `make test` | c0fe219 | Exit 0, 6 passed |
| `python3 -B -m unittest -v test_contract` | 03a40b9 with new tests | Exit 1, 0 of 3 passed. `FAILED (failures=3, errors=30)` |
| Base tests on branch | c0fe219 | No existing test edited. All 3 originals passed under `make test`. |
| `python3 -B -` with escaped keys, late failure, shifted move, descendant copy, equality and malformed operations | c0fe219 | Exit 0, `ordinary cases passed` |
| Same probe with nested arrays and shared lists | c0fe219 | Exit 0, four recursion errors caught and one wrong result |
| `python3 -B -` running both test modules against six in-memory variants | c0fe219 variants | Exit 0, all 6 tests passed on every variant |

The base imported `review.OhvIQC/jsonpatch.py` from the temporary extract. Its add-only implementation accepted malformed escapes (`AssertionError: PatchError not raised`) and lacked the new operations and input checks. Git status was clean before and after.

## Requirement

- [met] Pointer decoding, array bounds, target existence and sequential edits passed the contract cases and the nested `/~1~0//-` probe with a later invalid `01` index.
- [met] Move and copy passed the contract cases and a move from `/0` to `/1/k` followed by copying `/1` into `/1/k2`.
- [met] Input preservation passed the alias and rejection tests and a late failure after editing an inserted value.
- [not met] Deep independence between JSON paths failed for a shared input list.
- [not met] Finite document handling, deep equality and ignored extra members failed the nesting probes despite passing ordinary numeric, boolean and object comparisons.
- [met] Operation validation passed the rejection tests and probes for a tuple, missing fields and a malformed source pointer.
- [not covered] Required fields, null tests, missing copy sources and replacement independence have gaps demonstrated by the variants below.

## Existing tests

No existing tests, runner or project checks changed. The new `op` helper at `test_contract.py:7` builds operation objects for the required regression cases.

## Findings

1. **[error]** `jsonpatch.py:90` and `jsonpatch.py:83` — Recursive copying and comparison fail on finite arrays parsed by Python’s JSON decoder. Wrapping zero in 400 arrays and testing the root against itself produced `400 test RecursionError`. At 600 levels even an empty patch produced `600 empty RecursionError`.

2. **[error]** `jsonpatch.py:114` — Remove deep-copies an unused value. Removing the root of `7` with a 600-level array in the extra `value` field produced `600 remove RecursionError` instead of null. Only add and replace need to copy a value here.

3. **[error]** `jsonpatch.py:90` — With `a = []` and document `[a, a]`, adding 9 at `/0/-` produced `shared result [[9], [9]]` instead of `[[9], []]`. Python’s deepcopy preserves shared references, so the edit also changes an unrelated JSON path.

4. **[error]** `test_contract.py:47` and `test_contract.py:82` — All six tests still passed when I independently allowed replace without value, defaulted a missing move source to the destination, supplied null for a missing object copy source, rejected every null test, or retained a replacement value by reference. Add explicit cases for these paths, including a nested edit of a mutable replacement followed by a failing operation.