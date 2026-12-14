## Verdict

Does not meet requirement — the implementation passed every probe, but all 12 tests also passed with three independently introduced defects.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | a408950 | Exit 0, 9 passed |
| `make test` | a408950 | Exit 0, 12 passed, including all 3 original tests |
| `python3 -B -m unittest -v test_contract` | e899cbe with new tests, verified import from temporary archive | Exit 1, 1 of 9 methods passed. Subtests included `AssertionError: PatchError not raised` and the summary was `FAILED (failures=3, errors=49)` |
| `python3 -B -` | a408950 imported from a temporary directory | Exit 0, all 5 probe groups passed |
| `make test` on each isolated negative control | Temporary copies of a408950 | Exit 0, 12 passed each time despite the defects below |

## Requirement

- [met] Atomicity and independence — the aliasing and replacement tests passed, as did a shared dictionary probe with a later failure.
- [met] Deep values and root edits — the depth and recursion tests passed. A 2,100-level object survived replacement, comparison, a move to root and root removal with the recursion limit unchanged.
- [met] Pointers, array bounds and sequential edits — the success and rejection tests passed, as did probes using `/~0~1//00/1`, invalid indexes and a missing parent.
- [met] Copy and move — the operation tables and probes passed for a shifted destination parent, descendant copy, forbidden descendant move and identical pointers.
- [met] Equality, subclasses and validation — the contract tests and probes passed for nested subclasses, numeric equality, false versus zero, malformed operations and missing values.
- [not met] Effective regression coverage — three incorrect implementations passed the full suite. The runner and project checks were unchanged.

## Existing tests

No existing tests were edited. The new `JSONList` and `JSONString` fixtures at `test_contract.py:9` and `:13` exercise subclasses. The `op` helper at `:17` builds operation objects. Git status was clean before and after testing.

## Findings

1. **[error]** `test_contract.py:35` — The move tests catch incorrect final indexes but miss resolving the destination parent too early. Moving `/0` to `/1/-` in `[9, {}, []]` should produce `[{}, [9]]`. A control that looked up the parent before removal produced `[{'-': 9}, []]` and passed all 12 tests.

2. **[error]** `test_contract.py:174` — `test_required_test_value` uses target `1`, so defaulting an omitted value to null still raises a comparison error. This was the only new test method that passed on the add-only base. The faulty control printed `missing value on null returned None` and passed the suite. Use a null target to distinguish omission from explicit null.

3. **[error]** `test_contract.py:76` — Invalid escapes are tested only in `path`. A control that skipped escape validation in `from` passed all tests and returned `8` when copying `/~3` to root from `{"~3": 8}`. Assert `PatchError` with that literal key present so a missing key cannot mask the defect.