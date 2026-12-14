## Verdict

Does not meet requirement — I read the finite JSON restriction as part of validating the documents argument. Only that validation failure affects the functional verdict.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | fe536d7 | Exit 0, 7 passed |
| `make test` | fe536d7 | Exit 0, 26 passed |
| `python3 -B -m unittest -v test_named` | d894f2b, verified archive import | Exit 1, all 7 errored including subtests. `NotImplementedError: named patching is not implemented`, `FAILED (errors=15)` |
| Base tests on branch | fe536d7 | All 19 ran unchanged in the suite |
| `python3 -B -` in a temporary directory | fe536d7 | Exit 0, valid cases passed. Invalid values were accepted as shown below |
| `python3 -B -` with in-memory changes and unittest discovery | fe536d7 | Exit 0, all 26 passed for each faulty variant cited below |

## Requirement

- [not met] Reject invalid documents. The outer validation test covers names and argument types but misses invalid values.
- [met] Validate operations and skip items for empty mappings. The empty mapping test and probes with `42` versus `[42]` passed.
- [met] Apply the full patch in order and preserve scalar kinds. The order and root tests passed, as did copy, add and remove with names `π` and `""` and nested `[False, 1, 1.0]`.
- [met] Preserve independence and atomicity. The independence and late error tests passed, as did shared-list identity checks across calls and failures at a later remove or document.
- [met] Support subclasses and deep nesting. The subclass and depth tests passed, as did an OrderedDict with list and string subclasses and a copy through 2,002 mixed containers with the recursion limit unchanged.
- [met] Collect effective new regressions and preserve existing checks. All seven failed on base. The diff leaves apply_patch, existing tests, Makefile and checks intact.

## Existing tests

No existing test changed. The new operation builder at `test_named.py:9`, subclass fixtures at lines 90–95 and recursion-limit spy at line 111 exercise patch semantics, input types and depth.

Git status was clean before and after testing.

## Findings

1. **[error]** `jsonpatch.py:150` — **Introduced.** `apply_named` checks names and delegates values to an engine that assumes valid JSON. With an empty patch the probe printed `accepted {'doc': inf} same object True` and `accepted {'doc': {1: 2}} same object False`. Both should raise `PatchError`. Add invalid nested values to `test_outer_validation_and_empty_mapping` and validate iteratively before patching.

2. **[misleading]** `test_named.py:40` — **Introduced.** The mixed numeric assertion accepts two floats because Python equates `1` and `1.0`. Returning the expected operand after a successful root test passed all 26 tests. Assert each result’s type separately.

3. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also mismatch a boolean and an integer. That alone rejects the comparison. Converting mixed numbers to floats passed the suite despite losing precision. Keep the flags identical to isolate the numeric mismatch.

4. **[pre-existing]** `test_contract.py:104` — The object rejection case changes keys. Skipping same-type scalar values under matching keys passed the suite. Compare `{"x": 1}` against `{"x": 2}` to catch this.

5. **[pre-existing]** `test_contract.py:230` — The boolean rejection cases use integers. Allowing booleans to equal floats passed the suite. Include `True` versus `1.0` and `False` versus `0.0`.

6. **[pre-existing]** `test_contract.py:232` — The malformed copy source lacks a leading slash. Accepting invalid tilde escapes in source pointers passed the suite. Use an existing literal key `~2` and require `from="/~2"` to fail for both copy and move.