## Functional verdict

DOES NOT MEET

The branch correctly delegates patch execution to `apply_patch`, but fails the explicit requirement to reject named documents containing invalid JSON values.

## Findings

| Origin | Location | Issue |
|---|---|---|
| **Branch — blocking** | `jsonpatch.py:149–154` — `apply_named` | Validates the outer dictionary and names but never validates document values. For example, `apply_named({'x': float('inf')}, [])` returns infinity, and `apply_named({'x': [{1: 'bad'}]}, [])` accepts a non-string object key. Both must raise `PatchError`. |
| **Branch** | `test_named.py:76–87` — `test_outer_validation_and_empty_mapping` | Tests invalid mappings and names but supplies no invalid document values. Consequently, the blocking validation defect passes the entire suite. |
| **Branch** | `test_named.py:28–40,60–74` | All standalone `test` operations succeed. The failing assertion is preceded by an `add`. I verified that an implementation silently skipping every standalone `test` operation still passes all 26 tests. |
| **Branch** | `test_named.py:28–55,104–120` | Empty-patch tests do not verify numeric scalar preservation. An implementation converting root integers to floats exclusively for empty patches passes all 26 tests. |
| **Pre-existing** | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both large-integer precision cases also contain an independent boolean-versus-number mismatch. That mismatch guarantees rejection even with incorrect numeric comparison. I verified that converting mixed numeric operands to floats before comparison passes the entire suite. |
| **Pre-existing** | `test_contract.py:72–117,260–265` | Missing move sources are tested through identical pointers or missing `from` fields. The suite accepts an implementation silently skipping moves from nonexistent object members to distinct destinations. |
| **Pre-existing** | `test_contract.py:72–117,226–237` | Invalid pointer escapes are tested for `path`, but malformed tilde escapes in `from` lack equivalent coverage. A modified implementation accepting malformed source escapes passes the entire suite. |

The pre-existing coverage gaps do not affect the named API verdict. I found no separate implementation defect in the unchanged engine for valid finite JSON inputs.

## Verification

- Branch `make test` — **26 passed**.
- Base `make test` — **19 passed**.
- All seven new test methods fail against the base implementation.
- Existing `apply_patch`, tests, Makefile, and project checks are unchanged.
- Review and mutation checks ran in temporary copies. The project working tree remains clean.