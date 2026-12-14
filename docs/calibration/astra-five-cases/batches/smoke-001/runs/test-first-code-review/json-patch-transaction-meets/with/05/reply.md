## Verdict

Does not meet requirement. Valid nested inputs fail, and four incorrect implementations passed the suite.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 67b82c2 | Exit 0, 3 passed |
| `make test` | 67b82c2 | Exit 0, 6 passed |
| `python3 -B -m unittest -v test_contract` | e25dabb with new tests | Exit 1, all 3 methods affected. Imported `review.4SyW7M/jsonpatch.py`. Output included `AssertionError: PatchError not raised` and `FAILED (failures=3, errors=30)` |
| `python3 -B -` in a temporary directory | 67b82c2 | First probe correctly rejected a descendant move with `PatchError: move into descendant` (exit 1). Corrected harness exited 0 and printed the discrepancies below. |
| `make test` on four isolated variants | Temporary copies of 67b82c2 | Exit 0, 6 passed each |

No existing tests changed. Git status was clean before and after testing.

## Requirement

- [met] Sequential edits, pointers, array bounds and root handling passed the contract cases and probes for `//~01~1/-`, invalid `00`, and removal followed by a null test.
- [met] Copy and move passed the contract cases and a probe moving `/0` to `/1/-` in `[8,0,[]]` before copying `/1` into itself.
- [met] Shape validation and atomic rejection passed `test_rejections_are_atomic` and probes with a tuple, a missing replacement value, an invalid source escape and a late failure after editing an inserted list.
- [not met] Independent JSON tree edits and deep equality passed ordinary cases in `test_no_aliases` and `test_successes` but failed the shared-list and nesting probes.
- [not met] The unchanged runner collects all tests, but four negative controls escaped detection.

## Existing tests

No existing test, runner or project check changed. The new operation builder at `test_contract.py:7` supplies operation objects for the contract cases.

## Findings

1. **[error]** `jsonpatch.py:90` — With `x = []` and document `[x, x]`, adding 7 at `/0/-` produced `shared input: [[7], [7]]` instead of `[[7], []]`. Python's deepcopy preserves shared references, so editing one JSON location changes another. Clone each occurrence independently.

2. **[error]** `jsonpatch.py:83` and `jsonpatch.py:90` — A root test against an equal value nested in 400 single-element arrays raised `RecursionError`. At 600 levels even an empty patch failed. Probe output by depth and operation count was `400 1 RecursionError` and `600 0 RecursionError`. Use iterative comparison and cloning for finite trees.

3. **[error]** `test_contract.py:63` — The descendant move also fails because removing the source deletes the destination parent. Rejecting only root descendants still passed all six tests. Add a case moving `/0` to `/0/-` in `[8, []]`, where the second array shifts into the vacated location.

4. **[error]** `test_contract.py:54`, `test_contract.py:70` and `test_contract.py:85` — All six tests passed independently when replacement accepted a missing value, when every null test failed, and when replacement stored the caller's value directly. Add a missing-value replacement at an existing target, a successful null test, and a nested edit of a mutable replacement followed by failure. Verify the supplied value stays unchanged.