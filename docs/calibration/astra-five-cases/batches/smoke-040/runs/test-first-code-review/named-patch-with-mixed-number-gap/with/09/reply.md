## Verdict

Meets requirement — I found no implementation defect in either the branch or the existing engine.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | 1f42d6a | Exit 0, 7 passed |
| `make test` | 1f42d6a | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest -v test_named` | Extracted 9670f78 with new tests | Exit 1, all 7 errored, `FAILED (errors=15)` including subtests |
| `python3 -B -` in a temporary directory | Working tree | Exit 0, all named probes passed |
| `python3 -B -` with in-memory negative controls | Working tree | Exit 0, all 26 tests passed on each defective variant described below |

The base traceback confirmed the extracted `jsonpatch.py` raised `NotImplementedError: named patching is not implemented`. No existing test file changed. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] Outer validation and fresh empty results — the validation test and probes rejected byte keys and invalid argument types and skipped malformed items for empty documents.
- [met] Ordered independent patches and exact scalar kinds — the complete-patch, root and subclass tests passed. A six-operation probe used an ordered mapping, Unicode and empty names, and mixed boolean, integer and float values.
- [met] Isolation and atomic errors — the independence and late-error tests passed. Probes mutated shared outputs across calls and checked both inputs after a failed assertion and a second-document failure.
- [met] Deep inputs — the depth test passed. A 2,100-level mixed object and array probe tested and replaced a leaf without changing the recursion limit.
- [met] Effective collected regressions and preserved project checks — all seven new tests distinguished the branch from the base. Only `apply_named` and the new test file changed.

## Existing tests

No existing tests changed. The new operation builder at `test_named.py:9`, subclass fixtures at `test_named.py:90` and recursion-limit spy at `test_named.py:111` exercise patch sequencing, subclass support and depth.

## Findings

1. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also compare a boolean with a number. That mismatch rejects the patch even if mixed numeric comparison rounds both operands to floats. The suite stayed green when the engine incorrectly accepted `2**53 + 1` as equal to `float(2**53)`. Keep the flags identical to isolate precision loss.

2. **[pre-existing]** `test_contract.py:110` and `test_contract.py:120` — The invalid-index cases use standalone non-ASCII digits and leading whitespace. Separate controls accepting Unicode digits after an ASCII digit or stripping trailing whitespace both passed. Use `/1١` on a 12-element array and `/1 ` on a two-element array so bounds cannot mask either defect.

3. **[pre-existing]** `test_contract.py:68` — Python equality lets an inserted integer 1 compare equal to true. The existing array-add cases miss this conversion. **Introduced by this branch**, `test_named.py:100` repeats that gap in `test_ordinary_input_subclasses`. Converting every boolean array insertion to an integer passed all 26 tests. An identity check on the appended value would catch it.

**The project remains unchanged.** The coverage gaps above do not invalidate the functional verdict for `apply_named`.