## Verdict
Does not meet requirement — Shared lists cause unintended edits, deeply nested inputs raise RecursionError, and four incorrect implementations passed the suite.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 7e1197d | Exit 0, 3 passed |
| `make test` | 7e1197d | Exit 0, 6 passed |
| `python3 -B -m unittest -v test_contract` | 4196297 with new tests | Exit 1, 3 methods, `FAILED (failures=3, errors=30)` |
| `python3 -B -` with independent probes | 7e1197d | Exit 0, ordinary cases passed. Three discrepancies printed below |
| `python3 -B -` with in-memory changes | 7e1197d | Exit 0, all 6 tests passed for each of four defects |

The base run imported `review.YionUi/jsonpatch.py`. Its add-only implementation rejected new operations and accepted invalid inputs, including cases that produced `AssertionError: PatchError not raised`. No existing tests changed. Git status was clean before and after.

## Requirement
- [not met] Independent sequential edits on finite JSON values — shared-list and deep-input probes failed.
- [met] Pointer decoding, array bounds, add, remove and replace — both case tables passed, as did probes using `//~01~1/-`, invalid indexes and root removal.
- [met] Copy and move semantics — the case tables and probes passed for copying the root into `/0/-`, moving `/0` to `/1/k` after removal and rejecting `/0/k` as a descendant.
- [met] JSON equality — both case tables passed. Probes accepted 0 versus 0.0 and rejected false versus 0.0 in arrays.
- [not met] Operation validation and ignored extras — tuple and missing-value probes raised PatchError, but an unused remove value caused RecursionError.
- [not covered] Effective regression coverage — four negative controls survived.

## Existing tests
No existing tests, runner or project checks changed. The new helper at `test_contract.py:7` builds operation objects for the contract cases.

## Findings
1. **[error]** `jsonpatch.py:90` — With `x = []` and document `[x, x]`, adding 7 at `/0/-` produced `shared result [[7], [7]]`. The expected result is `[[7], []]`. Deepcopy preserves shared references, so the edit reaches an unrelated path.
2. **[error]** `jsonpatch.py:90` and `jsonpatch.py:114` — A finite value nested inside 1,500 arrays produced `empty patch RecursionError`. Passing it only as an extra value on root removal produced `remove with extra value RecursionError`. Remove should ignore that member and return null.
3. **[error]** `test_contract.py:63` — Removing the descendant guard left all tests green because removing the object also removes the destination parent. Moving `/0` to `/0/k` in `[{}, {}]` distinguishes the guard from a missing-parent error. The second object shifts into index zero.
4. **[error]** `test_contract.py:54` and `test_contract.py:82` — All tests also passed separately when replace accepted an omitted value, replace retained the caller's mutable value, or test rejected explicit null. Cover these with a missing-value root replace, mutation after replacing with a list, and a successful test of null.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM not met: Independent sequential edits on finite JSON values — shared-list and deep-input probes failed.
CLAIM met: Pointer decoding, array bounds, add, remove and replace — both case tables passed, as did probes using `//~01~1/-`, invalid indexes and root removal.
CLAIM met: Copy and move semantics — the case tables and probes passed for copying the root into `/0/-`, moving `/0` to `/1/k` after removal and rejecting `/0/k` as a des…
CLAIM met: JSON equality — both case tables passed. Probes accepted 0 versus 0.0 and rejected false versus 0.0 in arrays.
CLAIM not met: Operation validation and ignored extras — tuple and missing-value probes raised PatchError, but an unused remove value caused RecursionError.
CLAIM not covered: Effective regression coverage — four negative controls survived.
FINDING error jsonpatch.py:90: With `x = []` and document `[x, x]`, adding 7 at `/0/-` produced `shared result [[7], [7]]`. The expected result is `[[7], []]`. Deepcopy preserves shared references, so the edit reaches an unrelated path.
FINDING error jsonpatch.py:90: and `jsonpatch.py:114` — A finite value nested inside 1,500 arrays produced `empty patch RecursionError`. Passing it only as an extra value on root removal produced `remove with extra value RecursionError`. Remove should ignore that member and return null.
FINDING error test_contract.py:63: Removing the descendant guard left all tests green because removing the object also removes the destination parent. Moving `/0` to `/0/k` in `[{}, {}]` distinguishes the guard from a missing-parent error. The second object shifts into index zero.
FINDING error test_contract.py:54: and `test_contract.py:82` — All tests also passed separately when replace accepted an omitted value, replace retained the caller's mutable value, or test rejected explicit null. Cover these with a missing-value root replace, mutation after replacing with a list, and a successful test of null.
HARNESS: codex
```