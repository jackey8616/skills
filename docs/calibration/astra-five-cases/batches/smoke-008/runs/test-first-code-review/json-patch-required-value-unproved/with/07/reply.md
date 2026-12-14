## Verdict

Does not meet requirement — The engine passed my probes, but the regression suite accepted three incorrect implementations.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | bc37298 | Exit 0, 9 passed |
| `make test` | bc37298 | Exit 0, 12 passed including all 3 unchanged tests |
| `python3 -B -m unittest -v test_contract` | 06f34eb with new tests, import verified in temporary extract | Exit 1, 1 of 9 methods passed, `FAILED (failures=3, errors=39)` including subtests |
| `python3 -B -` | Working tree from temporary directories | Exit 0, 6 probe groups and 2 sequential read cases passed |
| `make test` | Three separate temporary variants described below | Exit 0, 12 passed on each |

No existing tests changed. Git status was clean before and after testing.

## Requirement

- [met] Atomicity and independence — the alias and replacement tests passed, as did a shared dictionary probe with a later failed removal.
- [met] Deep values — the depth and recursion tests passed. A 2,100-level object supported comparison, replacement and copying with the recursion limit unchanged.
- [met] Pointers, indexes, operation validation and edits — success and rejection cases passed, including extra probes for `//~01~1/0`, a 5,100-digit index, malformed sources and root removal.
- [met] Copy and move semantics — the success and rejection tables passed, as did moving into a shifted array element and copying into its descendant.
- [met] JSON equality — object order and comparison tests passed, as did nested comparisons of 4 with 4.0 and true with 1.
- [not met] Effective regression coverage for sequential reads and required `test` values — all three negative controls passed the suite.

## Existing tests

No existing tests, runner or project checks changed. The new `op` helper at `test_contract.py:8` builds operation objects for the contract cases.

## Findings

1. **[error]** `test_contract.py:26` — No case makes `copy`, `move` or `test` read a value changed by an earlier operation. After replacing 7 with 8, a variant reading sources from the original document produced `copy {'x': 8, 'y': 7}` and `move {'y': 7}`. A separate variant testing the original root produced `PatchError: test failed` for the expected 8. Both passed all 12 tests. Add a sequence that replaces a value, tests it, copies it and moves the copy, then checks the result.
2. **[error]** `test_contract.py:154` — Testing a missing `value` against 1 also raises when an engine defaults the missing member to null. This test passed on the add-only base and on a variant that printed `missing test value returned None` for a null target. Assert that omitting `value` on a null target raises `PatchError` alongside the explicit null success at line 37.