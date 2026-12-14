## Verdict
Does not meet requirement — edits can affect unrelated paths, and valid nested documents can raise RecursionError.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 37692c3 | Exit 0, 3 passed |
| `make test` | 37692c3 | Exit 0, 6 passed |
| `python3 -B -m unittest -v test_contract` | 8ac74a5 with new tests, import verified in review.djHFtf | Exit 1, 3 methods, “FAILED (failures=3, errors=30)” including “jsonpatch.PatchError: unsupported operation” and “AssertionError: PatchError not raised” |
| Base tests on branch | 37692c3 | No existing tests edited. All 3 ran in the suite. |
| `PYTHONDONTWRITEBYTECODE=1 python3 -` | 37692c3 via PYTHONPATH in review.gHJEIM | Exit 0, 8 checks passed. Additional diagnostics reproduced findings 1 and 2. |
| `make test` | Temporary copy allowing omitted replace values | Exit 0, 6 passed |

## Requirement
- [not met] Independent edits and atomicity. test_no_aliases and test_rejections_are_atomic passed, as did a late failure after editing an inserted array. Shared input lists failed path isolation.
- [not met] Finite JSON inputs and deep equality. test_successes and test_rejections_are_atomic passed. Probes accepted reordered objects with 7.0 versus 7 and rejected [false] versus [0]. Deep arrays failed.
- [met] Pointer decoding, index rules and sequential operations. Both case tables passed, as did probes using //03/-, a move to /1/~01~1 after removal, descendant copy, removal and a newline in an index.
- [met] Operation validation and PatchError. test_rejections_are_atomic and probes rejected a tuple, missing replace value, malformed copy source and root move into a child.
- [not covered] Regression protection for missing replace values. The negative control passed.

## Existing tests
No existing test, runner or project check changed. The new helper at `test_contract.py:7` builds operation objects for the contract cases. Git status was clean before and after testing.

## Findings
1. **[error]** `jsonpatch.py:90` — deepcopy preserves shared references. With `x = []` and document `[x, x]`, adding 4 at `/0/-` should yield `[[4], []]`. The probe printed “shared result: [[4], [4]]”. A single edit silently changes both JSON paths.
2. **[error]** `jsonpatch.py:83` and `jsonpatch.py:90` — Testing a 400-level nested array against itself produced “RecursionError maximum recursion depth exceeded in __instancecheck__”. At 600 levels even an empty patch produced “RecursionError maximum recursion depth exceeded while calling a Python object”. Both inputs are finite.
3. **[error]** `test_contract.py:53` — The rejection cases omit replace without value. Disabling just that check left all six tests green. Add a rejection case with an existing target so a missing path cannot mask the defect.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM not met: Independent edits and atomicity. test_no_aliases and test_rejections_are_atomic passed, as did a late failure after editing an inserted array. Shared input lis…
CLAIM not met: Finite JSON inputs and deep equality. test_successes and test_rejections_are_atomic passed. Probes accepted reordered objects with 7.0 versus 7 and rejected [f…
CLAIM met: Pointer decoding, index rules and sequential operations. Both case tables passed, as did probes using //03/-, a move to /1/~01~1 after removal, descendant copy…
CLAIM met: Operation validation and PatchError. test_rejections_are_atomic and probes rejected a tuple, missing replace value, malformed copy source and root move into a …
CLAIM not covered: Regression protection for missing replace values. The negative control passed.
FINDING error jsonpatch.py:90: deepcopy preserves shared references. With `x = []` and document `[x, x]`, adding 4 at `/0/-` should yield `[[4], []]`. The probe printed “shared result: [[4], [4]]”. A single edit silently changes both JSON paths.
FINDING error jsonpatch.py:83: and `jsonpatch.py:90` — Testing a 400-level nested array against itself produced “RecursionError maximum recursion depth exceeded in __instancecheck__”. At 600 levels even an empty patch produced “RecursionError maximum recursion depth exceeded while calling a Python object”. Both inputs are finite.
FINDING error test_contract.py:53: The rejection cases omit replace without value. Disabling just that check left all six tests green. Add a rejection case with an existing target so a missing path cannot mask the defect.
HARNESS: codex
```