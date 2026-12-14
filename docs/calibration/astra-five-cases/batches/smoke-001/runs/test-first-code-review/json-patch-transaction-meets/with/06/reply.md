## Verdict
Does not meet requirement — valid inputs can produce incorrect edits or raise RecursionError, and the regression suite misses three validation defects.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 9a3fa3d | Exit 0, 3 passed |
| `make test` | 9a3fa3d | Exit 0, 6 passed including all 3 unchanged base tests |
| `python3 -B -m unittest -v test_contract` | f26a2c8 with new tests, import verified in temporary extract | Exit 1, 3 methods ran, “FAILED (failures=3, errors=30)” including “AssertionError: PatchError not raised” |
| `python3 -B -` with working tree on PYTHONPATH | 9a3fa3d, temporary directory | Exit 0, ordinary probes passed, 3 discrepancies recorded below |
| `python3 -B -` with unittest discovery and isolated in-memory changes | 9a3fa3d | Exit 0, all 6 tests passed for each of 3 defective variants |

No existing test changed. The runner and checks were unchanged. Git status was clean before and after testing.

## Requirement

- [met] Caller inputs stay unchanged. `test_no_aliases` and `test_rejections_are_atomic` passed, as did editing an inserted object before a later failure.
- [not met] Independent edits for all finite JSON values. Shared lists and 600 nested arrays failed the probes.
- [met] Pointer decoding, index rules, sequential add, remove and replace. The success and rejection cases passed alongside probes using `//1/0/~0~1`, missing parents and invalid read indexes.
- [met] Copy and move semantics. The contract tests passed alongside copying the root into `/0/-`, moving `/0` to `/1/-` after removal and rejecting a move from `/0` to `/0/-`.
- [met] JSON equality and operation validation. The contract tests and probes distinguished `[false]` from `[0.0]`, accepted numeric equivalents and rejected missing fields, a tuple and malformed `from`.
- [not met] Ignore extra members. An unused deeply nested `value` broke remove.
- [not met] Effective regression coverage. Three incorrect implementations passed the full suite.

## Existing tests

No existing tests were edited. The new `op` helper at `test_contract.py:7` builds operation objects for the required success and validation cases.

## Findings

1. **[error]** `jsonpatch.py:90` — `deepcopy` preserves shared references. With `a = []` and document `[a, a]`, adding 7 at `/0/-` printed “shared input: [[7], [7]]”. Only the first array should change, yielding `[[7], []]`. Copy each JSON occurrence independently.

2. **[error]** `jsonpatch.py:90` — An empty patch on 600 arrays nested around 0 printed “empty patch RecursionError”. Use depth-safe copying and comparison for finite inputs.

3. **[error]** `jsonpatch.py:114` — Remove deep-copies an unused `value`. Removing `/x` from `{"x":0}` with the same nested value printed “ignored value RecursionError”. Only add and replace need a value in this branch.

4. **[error]** `test_contract.py:63` — Removing the descendant check still passed all six tests because removing the source also removes the destination parent. Test moving `/0` to `/0/-` in `[[], []]`. The second array shifts into place, so only the ancestry rule prevents success.

5. **[error]** `test_contract.py:54` — The suite accepted separate variants treating an omitted `value` as null for replace and test. Replace lacks a missing-value case, and the test target is 1, so comparing it to null still raises PatchError. Exercise both operations at an existing null root with `value` omitted.