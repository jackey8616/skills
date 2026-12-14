## Verdict
Meets requirement — all 12 tests and five independent probe groups passed.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | cc6c439 | Exit 0, 9 passed |
| `make test` | cc6c439 | Exit 0, 9 new and 3 existing tests passed |
| `python3 -B -m unittest -v test_contract` | 0a2f982 with new tests, import verified | Exit 1, 9 methods, `FAILED (failures=3, errors=39)` including subtests |
| `python3 -B -m unittest -v test_contract.Contract.test_required_test_value` | Base, then temporary branch copy with the missing-value check disabled for test | Base passed, exit 0. Modified copy failed, exit 1, `KeyError: 'value'` |
| `PYTHONPATH="$root" PYTHONDONTWRITEBYTECODE=1 python3 -` | cc6c439 from a temporary directory | Exit 0, all five groups below passed |

No existing tests changed. The working tree was clean before and after testing.

## Requirement
- [met] Atomicity and independent copies — alias and replacement tests plus a shared dictionary reused across inputs and a late failure.
- [met] Depth and recursion limit — depth tests plus add, test and replace through 2,200 nested objects.
- [met] Pointers and sequential edits — success and rejection tests plus escaped, empty and numeric keys, invalid indexes and root removal followed by replacement.
- [met] Move and copy — success and rejection tests plus a shifted destination parent, descendant copy and forbidden descendant move.
- [met] JSON equality and validation — order, required-value and rejection tests plus nested false versus 0.0, malformed sources and invalid operation shapes.

## Existing tests
All three add tests and the runner remain intact. The new `op` helper at `test_contract.py:8` builds operation objects for the contract cases.

## Findings
1. **[misleading]** `jsonpatch.py:1` — The module says “never copied into an evaluated project” even though it is the implementation under review.
2. **[misleading]** `test_contract.py:152` — In isolation, the missing-value test passes on the base because it rejects every test operation with `jsonpatch.PatchError: unsupported operation`. The suite includes successful test operations, and the negative control confirmed this case catches a missing guard.

== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Atomicity and independent copies — alias and replacement tests plus a shared dictionary reused across inputs and a late failure.
CLAIM met: Depth and recursion limit — depth tests plus add, test and replace through 2,200 nested objects.
CLAIM met: Pointers and sequential edits — success and rejection tests plus escaped, empty and numeric keys, invalid indexes and root removal followed by replacement.
CLAIM met: Move and copy — success and rejection tests plus a shifted destination parent, descendant copy and forbidden descendant move.
CLAIM met: JSON equality and validation — order, required-value and rejection tests plus nested false versus 0.0, malformed sources and invalid operation shapes.
FINDING misleading jsonpatch.py:1: The module says “never copied into an evaluated project” even though it is the implementation under review.
FINDING misleading test_contract.py:152: In isolation, the missing-value test passes on the base because it rejects every test operation with `jsonpatch.PatchError: unsupported operation`. The suite includes successful test operations, and the negative control confirmed this case catches a missing guard.
HARNESS: codex