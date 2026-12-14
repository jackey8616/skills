## Verdict
Does not meet requirement — a valid string-keyed object fails a root `test` against itself.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | da93650 | 9 passed, exit 0 |
| `make test` | da93650 | 12 passed, exit 0 |
| `python3 -B -m unittest -v test_contract` | 5f30720 with new tests, verified temporary import | 1 of 9 methods passed, exit 1. `FAILED (failures=3, errors=43)` including subtests |
| Base tests on branch | da93650 | All 3 passed under `make test`. No existing tests changed. |
| `python3 -` probes outside the repo | da93650 | Shared inputs, 2,200 levels, edits, validation, moves, copies and ordinary equality passed. OrderedDict failed, exit 1. |
| `python3 -` missing-value control | In-memory variant of da93650 | Original binding passed, exit 0. With the variant bound, 1 failed as intended, exit 1. `AssertionError: PatchError not raised` |

## Requirement

- [met] Atomicity, independent occurrences and depth — independence and recursion tests passed, as did probes with a shared dict, late failure and 2,200 nested objects.
- [met] Operation validation, pointers and sequential edits — success and rejection cases passed, plus probes with `/~0~1//03/0`, malformed `from`, invalid indexes and root removal.
- [met] Copy and move — contract cases and probes passed for a destination parent shifted by removal, descendant copy and prohibited descendant move.
- [not met] Deep JSON equality — ordinary order, numeric and boolean tests passed. A string-keyed dict subclass failed the self-comparison below.
- [met] Regression collection and preservation — unchanged runner collected all 12 tests. Only `test_required_test_value` passed on the base because it rejects every `test`. The control confirmed this test catches an implementation treating missing `value` as null.

## Existing tests

No existing tests or project checks changed. The new `op` helper at `test_contract.py:8` builds operation objects for the required regression cases. Git status was clean before and after.

## Findings

1. **[error]** `jsonpatch.py:98` — `clone` converts dict subclasses to plain dicts at line 79. Then `equal` rejects different Python types before comparing object members. I counted `OrderedDict` as a string-keyed JSON object because it is a dict subclass supported by Python’s JSON decoder. This probe raised `jsonpatch.PatchError: test failed` at line 140.

```python
from collections import OrderedDict
from jsonpatch import apply_patch

obj = OrderedDict(x=1)
apply_patch(obj, [{"op": "test", "path": "", "value": obj}])
```

Compare containers by JSON kind before checking exact Python types, and add this case to the regression suite.