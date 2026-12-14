## Verdict

Does not meet requirement — All 12 tests pass, but two incorrect implementations also pass the full suite. The working implementation passed both counterexamples.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 28d2bec | Exit 0, 9 passed |
| `make test` | 28d2bec | Exit 0, 12 passed, including all 3 unchanged base tests |
| `python3 -B -m unittest -v test_contract` | 7063715 with new tests, import verified in temporary extract | Exit 1, 9 tests, `FAILED (failures=3, errors=49)` including subtests. Only `test_required_test_value` passed because the base rejects every test operation. |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | 28d2bec, temporary directory | Exit 0, all 5 probe groups passed |
| `make test` per temporary variant | 28d2bec with one defect at a time | Exit 0, 12 passed each for early destination lookup and ordered key comparison. Both follow-up probes exited 1. |
| `make test` per temporary variant | Other negative controls | Exit 2 each. Missing test value, Python equality, missing ancestry check, direct input mutation and raw source splitting produced 1, 3, 1, 30 and 3 failures or errors respectively. |

## Requirement

- [met] Sequential edits and root behavior — `test_successes` and a six-operation sequence plus root removal, add and copy.
- [met] Pointer, index and operation validation — `test_rejections_are_atomic` and probes with newline indexes, malformed sources, tuple operations and missing parents.
- [met] Atomicity and independent copies — alias and replacement tests plus a shared dictionary used in both inputs before a late failed test.
- [met] Deep nesting — depth and recursion tests plus a 2,100-level object test, replacement and copy with the recursion limit unchanged.
- [met] JSON equality and subclasses — success and rejection tests plus three key permutations, nested subclasses and false versus zero.
- [not met] Effective regression coverage — two negative controls escaped detection. The runner and existing checks are unchanged.

## Existing tests

No existing test changed. `test_contract.py:9–18` adds JSONList and JSONString for subclass checks and the op helper for operation construction. Git status was clean before and after testing.

## Findings

1. **[error]** `test_contract.py:35` — The array moves exercise final indexes but never shift the destination parent. Resolving that parent before removal still passed all 12 tests. Moving `/0` to `/1/k` in `[1, {}, {}]` should give `[{}, {"k": 1}]`. The variant produced `AssertionError: [{'k': 1}, {}]`. Add this case to guard post-removal lookup.

2. **[error]** `test_contract.py:169` — Both order checks here and at line 51 start with keys b, a and expect a, b. The stack in `jsonpatch.py:77–80` reverses insertion order during cloning, so both comparisons receive identical key order. Replacing key-set equality with `list(a) == list(b)` passed all 12 tests. Testing an object against itself with keys a, b then raised `jsonpatch.PatchError: test failed`. Include both same-order and reordered inputs.