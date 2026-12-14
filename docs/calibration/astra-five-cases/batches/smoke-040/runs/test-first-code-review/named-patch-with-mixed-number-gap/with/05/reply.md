## Verdict

Meets requirement. I found no implementation defect in either the branch or the unchanged engine. The findings concern specific blind spots in otherwise effective tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | ea20370 | Exit 0, 7 passed |
| `make test` | ea20370 | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest -v test_named` | Archived 662c931 with new tests | Exit 1, all 7 errored, including subtests. The imported module was `review.JwNhjQ/jsonpatch.py`. |
| `PYTHONPATH="$root" python3 -B -` | Temporary directory, ea20370 | Exit 0, all named probes passed. The engine rejected both signed mixed-precision mismatches. |
| `python3 -B -` with in-memory negative controls | Temporary directories, ea20370 | Exit 0. Each faulty variant described below passed all 26 tests. |

Base failure excerpt

```text
NotImplementedError: named patching is not implemented
Ran 7 tests in 0.001s

FAILED (errors=15)
```

## Requirement

- **[met]** Outer validation and empty mappings. `test_outer_validation_and_empty_mapping` and probes with a boolean key, a range, and an empty dict subclass with operations `[42]` passed.
- **[met]** Complete ordered patching, exact scalar kinds and ordinary subclasses. The order, root and subclass tests passed, as did an add/copy/remove sequence using names `π` and `""`, an escaped key and mixed scalar types.
- **[met]** Independence and depth. The independence and deep tests passed. Probes checked every container identity across shared inputs, siblings, names and calls, plus 4,200 alternating containers with an unchanged recursion limit.
- **[met]** Atomic failure. `test_late_errors_leave_every_input_unchanged` and probes for a third-document failure and a late boolean-versus-number test raised `PatchError` with inputs intact.
- **[met]** All seven new tests were collected and failed on the base. The diff preserves `apply_patch`, existing tests, Makefile and project checks. Git status was clean before and after testing.

## Existing tests

No existing test changed. The new `op` helper at `test_named.py:9` builds operation inputs. The spy at `test_named.py:111` checks the recursion-limit constraint.

## Findings

1. **[misleading] Introduced on this branch — `test_named.py:45` and `test_named.py:110`.** The independence and depth tests replace each root with the same content it already has. Skipping container-to-container root replacements passed the entire suite because cloning the original also satisfies the identity checks. Use a distinct leaf in the replacement and verify it in both results.

2. **[misleading] Introduced on this branch — `test_named.py:40`.** The mixed numeric assertion accepts a change from integer `1` to float `1.0`. Returning the successful numeric test operand in place of the root passed all tests. Assert the two result types separately. The same equality gap predates the branch in `test_contract.py:221`.

3. **[pre-existing] `test_contract.py:269–270`, `test_mixed_numeric_rejections`.** Both precision cases also compare a boolean with a number. Converting mixed numbers to floats incorrectly accepted `[9007199254740993]` against `[9007199254740992.0]`, yet the boolean mismatches still triggered the expected errors. Keep the flags identical to isolate precision.

4. **[pre-existing] `test_contract.py:88` and `test_contract.py:129`.** Both missing-`from` copy cases have absent destinations. Defaulting the source to the destination still raised `PatchError` from lookup. Use an existing destination to isolate the required field.

5. **[pre-existing] `test_contract.py:88`, `test_rejections_are_atomic`.** Treating a non-string move source as the root still rejects the move to `/a` under the descendant rule. The faulty variant accepted `from: 1` with an empty destination path. That case would isolate source validation.