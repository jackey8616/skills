## Verdict
Does not meet requirement — The implementation passed all probes, but two incorrect implementations still passed all 12 tests.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 48e05ed | Exit 0, 9 passed |
| `make test` | 48e05ed | Exit 0, 12 passed including all 3 unchanged tests |
| `python3 -B -m unittest -v test_contract` | a7b5723 with new tests, import verified in temporary extraction | Exit 1, 1 of 9 methods passed, subtests reported `FAILED (failures=3, errors=49)` and `AssertionError: PatchError not raised` |
| `python3 -` with project on `PYTHONPATH` | 48e05ed from a temporary directory | Exit 0, all 5 probe groups passed |
| `make test` per temporary mutation | 48e05ed with one change per run | Missing test value defaults to null and leading zeros allowed on reads each passed 12/12, exit 0. Treating all numbers as equal produced `FAILED (failures=1)`, exit 2. |

No existing test changed, so no separate restoration run was needed. Git status was clean before and after.

## Requirement

- [met] Atomicity and independence — the alias and replacement tests passed, as did a shared dictionary probe with a later failing removal.
- [met] Deep nesting — the depth and recursion tests passed. A 2,100-level object survived replacement, comparison and a leaf copy without changing the recursion limit.
- [met] Pointer parsing, array bounds and sequential edits — the success and rejection tables passed. Probes included `/~1~0~1//-`, insertion followed by removal, and rejection of `/00` on an array.
- [met] Move, copy and root handling — the tables passed. Moving `/0` to `/1/k` resolved the shifted parent correctly, then copying `/1` into itself produced a finite result.
- [met] Equality, subclasses and validation — the contract tests passed. Probes confirmed nested subclass equality, boolean distinction, rejection of tuple operations and rejection of a missing test value at a null root.
- [not met] Effective regression coverage — the runner and project checks are unchanged, but the suite missed both defects below.

## Existing tests

No existing test was edited. The new fixtures at `test_contract.py:9` and `test_contract.py:13` exercise list and string subclasses. The helper at `test_contract.py:17` builds operation objects.

## Findings

1. **[error]** `test_contract.py:174` — The missing-value test uses target `1`. Defaulting an absent value to null still raises `PatchError` because the comparison fails. This test also passed on the base, which rejects every test operation. Add a case requiring `PatchError` for `apply_patch(None, [{"op": "test", "path": ""}])` alongside the explicit-null success case.

2. **[error]** `test_contract.py:108` — The malformed numeric indexes are exercised only through add. Allowing leading zeros on existing-element lookups left all 12 tests green. Require `PatchError` for a test of `/00` against `[None]` with explicit value `None`, so accepting the index would make the operation succeed.