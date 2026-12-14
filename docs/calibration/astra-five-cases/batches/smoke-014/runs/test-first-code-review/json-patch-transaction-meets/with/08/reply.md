## Verdict

Does not meet requirement — `test` rejects a valid string-keyed object compared with itself when it is an `OrderedDict`. All 12 project tests passed.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | cfd977e | Exit 0, 9 passed |
| `make test` | cfd977e | Exit 0, 12 passed, including all 3 unchanged tests |
| `python3 -B -m unittest -v test_contract` | aad3dff with new tests, verified import from temporary archive | Exit 1, 1 of 9 methods passed, `FAILED (failures=3, errors=43)` including subtests |
| `python3 -B -` with shared objects, 2,200 nested objects, escaped keys, invalid indexes, sequential edits and equality checks | cfd977e | `core probes passed`, then exit 1 on `jsonpatch.PatchError: test failed` |
| `python3 -B -` comparing the same object with ordered and plain dictionaries | cfd977e | Exit 0, reproduced the discrepancy in finding 1 |
| `python3 -B -m unittest -v test_contract.Contract.test_required_test_value` | Temporary copy treating omitted test values as null | Exit 1, 1 failure, `AssertionError: PatchError not raised` |

No existing test file changed. Git status was clean before and after testing.

## Requirement

- [met] Atomic, independent results — the aliasing and rejection tests passed, as did edits using a shared dictionary in both inputs followed by a failing removal.
- [met] Deep nesting without changing the recursion limit — both depth tests passed, plus a 2,200-level object comparison and copy to root.
- [met] Pointer decoding, array bounds and required parents — success and rejection cases passed, plus probes for `//~0~1-/1`, malformed source pointers and missing parents.
- [met] Sequential add, remove, replace, copy and move — the contract cases passed, plus a move into a shifted array element followed by a descendant copy.
- [met] Operation validation and required fields — rejection tests passed, plus probes for a tuple of operations and a missing test value.
- [not met] Deep JSON equality — numeric and boolean probes passed, but the object-order test uses only plain dictionaries and misses finding 1.
- [met] Regression collection and preservation — `make test` ran all 12 tests. The base and negative control confirmed the new tests detect missing or faulty behavior.

## Existing tests

No existing tests, runner or project checks changed. The new `op` helper at `test_contract.py:8` builds operation objects for the contract cases.

## Findings

1. **[error]** `jsonpatch.py:98` — `clone` creates a plain dictionary at line 79. The exact Python type check then rejects an `OrderedDict` before comparing its keys and values. For `obj = json.loads('{"a":1,"b":2}', object_pairs_hook=OrderedDict)`, `apply_patch(obj, [{"op":"test","path":"","value":obj}])` raised `jsonpatch.PatchError: test failed`. Changing only the expected value to `dict(obj)` passed. Compare containers by JSON kind before checking scalar types, and add a regression for this case.

`test_contract.py:159` passed on the base because the base rejects every `test` operation. The negative control confirmed it catches an omitted value treated as null.