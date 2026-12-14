## Verdict
Does not meet requirement — the engine passed my probes, but four incorrect implementations also passed all 12 tests.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 90356ce | Exit 0, 9 passed |
| `make test` | 90356ce | Exit 0, 12 passed |
| `python3 -B -m unittest -v test_contract` | 9a63010 with new tests, import verified in temporary extract | Exit 1, 9 methods, only `test_required_test_value` passed outright. `FAILED (failures=3, errors=49)` includes subtests |
| Base tests on branch | 90356ce | No existing tests edited. All 3 passed under `make test` |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | 90356ce from temporary directory | Exit 0, all 6 probe groups passed |
| `make test` per negative control | Four temporary variants of 90356ce | Each exited 0 with 12 passes. See findings |

## Requirement
- [met] Sequential edits and root handling — `test_successes` and `test_rejections_are_atomic`, plus a move into a shifted array element followed by descendant copy, replace and remove.
- [met] Pointer, index and operation validation — both case tables, plus escaped keys under an empty key, invalid read indexes, malformed sources and omitted values on null.
- [met] JSON equality — success, rejection and object order tests, plus nested subclasses, reordered keys, numeric equivalence and false versus zero.
- [met] Atomicity and independence — alias and replacement tests, plus a shared dictionary across document and replacement on success and subsequent failure.
- [met] Deep nesting — depth and recursion tests, plus comparison and leaf replacement through 2,100 dictionaries with the recursion limit preserved.
- [not met] Effective regression coverage — the four controls below demonstrate gaps. The runner and checks are unchanged.

## Existing tests
No existing test changed. The new `JSONList` and `JSONString` fixtures at `test_contract.py:9` and `:13` exercise subclass handling. The `op` helper at `:17` builds operation objects. Git status was clean before and after testing.

## Findings
1. **[error]** `test_contract.py:174` — Testing an omitted value against `1` accepts a comparison failure as proof of validation. Defaulting missing test values to null passed the suite and returned `None` for a missing value on a null root. Assert `PatchError` on that root.
2. **[error]** `test_contract.py:147` — Only lists are shared. A clone that reused repeated dictionaries passed and produced `[{'k': 9}, {'k': 9}]` after adding only to `/0/k` in `[x, x]` with `x = {}`. Check that the second dictionary stays empty for both document and operation inputs.
3. **[error]** `test_contract.py:76` — Invalid escapes are tested only in `path`. A permissive source decoder passed and copied `3` from `/~2` in `{"~2": 3}`. Use that existing key to require `PatchError` for malformed `from` pointers without a missing key masking the bug.
4. **[error]** `test_contract.py:187` — Checking the limit after return misses temporary changes. A variant that set it to 9,000 and restored it in `finally` passed. Monitor `sys.setrecursionlimit` during the call and assert it was never invoked.