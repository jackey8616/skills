## Verdict
Does not meet requirement — The implementation passed my probes, but three incorrect variants also passed all 12 tests.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 5f40149 | Exit 0, 9 passed |
| `make test` | 5f40149 | Exit 0, 12 passed |
| `python3 -B -m unittest -v test_contract` | 84fa411 with new tests, import verified in temporary extract | Exit 1, 1 of 9 methods passed. “FAILED (failures=3, errors=49)” including subtests |
| Base tests on branch | 5f40149 | All 3 passed in the suite. No existing test changed. |
| `python3 -B -` | 5f40149, temporary directory | Exit 0, “all probes passed” |
| `make test` per isolated defect | Temporary copies of 5f40149 | Findings 1–3 each passed 12/12, exit 0. Always-equal numbers, missing copy source defaulting to root, and missing replace value defaulting to null each produced “FAILED (failures=1)”, exit 2. |

## Requirement

- [met] Atomic edits and independent values — the alias and replacement tests passed, as did a probe sharing a dictionary across the document and an operation before a late failure.
- [met] Deep nesting and unchanged recursion limit — the depth tests passed, plus comparison and a move through 2,050 nested objects.
- [met] Pointer and index rules — success and rejection cases passed, plus probes using `/~0~1//00/1`, a trailing newline and an Arabic zero.
- [met] Sequential edits, root handling, copy and move — success and rejection cases passed, plus copying an array into itself and moving index 0 to `/1/q` after removal.
- [met] JSON equality, subclasses and validation — contract tests and probes passed for nested subclasses, negative numbers, boolean mismatches, malformed sources and missing values.
- [not met] Effective regression coverage — three negative controls passed the unchanged runner. The original tests and project checks remain intact.

## Existing tests

No existing test changed. New helpers `JSONList` and `JSONString` at `test_contract.py:9` and `:13` exercise subclass support. `op` at `:17` builds operation objects for the contract cases.

## Findings

1. **[error]** `test_contract.py:174` — Testing a missing value against 1 also raises PatchError if the engine silently substitutes null, because 1 differs from null. This was the only new test that passed on the add-only base. Use a null target so a missing value must fail while explicit null succeeds.
2. **[error]** `test_contract.py:147` — Both shared references are lists. A clone that reused dictionaries by identity passed every test. Repeat the case with a shared dictionary and edit one occurrence, then verify the other stays unchanged.
3. **[error]** `test_contract.py:62` — Equality alone lets an empty patch return the input itself. That variant passed every test. Mutate a nested container in the returned value and verify the original remains unchanged.

`git status --porcelain` was empty before and after testing.