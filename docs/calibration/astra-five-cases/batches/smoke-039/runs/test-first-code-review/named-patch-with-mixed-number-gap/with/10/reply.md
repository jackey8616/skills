## Verdict
Does not meet requirement

DOES NOT MEET

The branch accepts invalid document values. The separate findings about unchanged engine tests do not affect this verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_named` | bf83da8 | Exit 0, 7 passed |
| `make test` | bf83da8 | Exit 0, 26 passed, including all 19 unchanged tests |
| `python3 -B -m unittest -v test_named` | 2488b85 archive with new tests | Exit 1, all 7 errored, 15 errors including subtests. Verified the imported module was in the archive. |
| `python3 -B -` in temporary directories | bf83da8 | Exit 0. Valid inputs and atomic failures passed. Diagnostic probes reproduced finding 1. |
| `python3 -B -` with in-memory variants and unittest | bf83da8 | Exit 0. Each faulty variant described below passed all 26 tests. |

Base failure and selected probe output

```text
NotImplementedError: named patching is not implemented
FAILED (errors=15)
expected PatchError, got {'ok': 0, 'bad': inf}
expected PatchError, got {'ok': 0, 'bad': [nan]}
overwritten: {'bad': None}
stopped after 5000 list allocations
```

## Requirement

- [not met] Reject non-finite or non-JSON document values. See finding 1.
- [met] Validate mapping, names and operations list, returning fresh empty results without inspecting items. `test_outer_validation_and_empty_mapping` and probes with a bytes key, a range and an empty dict subclass with operations `[7]` passed.
- [met] Apply every operation independently in name order while preserving scalar kinds and isolation. The order, root, subclass and independence tests passed, as did a two-call probe with names `Ω` and `""`, shared `[False, 0, 0.0]`, an escaped key, copy and removal.
- [met] Propagate engine errors atomically. `test_late_errors_leave_every_input_unchanged` and probes with a late boolean comparison failure and a missing parent in the last document passed.
- [met] Support 2,000 levels without recursion-limit changes. The deep test and an alternating object/array probe with a root test and deep copy passed.
- [met] Add collected tests that fail on base and preserve the engine, tests and checks. Confirmed by both revisions and the diff.

## Existing tests

No existing tests or project checks changed. The new `op` helper at `test_named.py:9` builds operations, and the spy at `test_named.py:111` checks recursion-limit calls. Git status was clean before and after testing.

## Findings

1. **[error]** `jsonpatch.py:150` — Introduced by this branch. `apply_named` checks names but never validates their values. Even `{'bad': {3: 4}}` and `{'bad': ()}` pass with an empty patch. Root replacement can hide an invalid input. A self-referential list repeatedly allocates copies in the unchanged `clone` loop at lines 76–83 until interrupted. Validate each input iteratively before patching, tracking ancestors so shared acyclic values remain valid. `test_outer_validation_and_empty_mapping` misses invalid values under valid names.

2. **[error]** `test_named.py:40` — Introduced by this branch. The mixed numeric assertion accepts two floats because Python equates `1` and `1.0`. Returning the successful test operand for both numeric roots passed. At line 100, substituting integer `1` for appended `True` also passed. Check each affected value’s type or boolean identity.

3. **[pre-existing]** `test_contract.py:269` — Both large-number cases in `test_mixed_numeric_rejections` also mismatch a boolean and a number. The engine checks that mismatch first. Converting mixed numbers to float before comparison passed the suite despite losing precision at `2**53 + 1`. Keep the other fields identical.

4. **[pre-existing]** `test_contract.py:261` — The two non-root cases in `test_required_move_source` still raise `PatchError` if missing `from` defaults to the root, because the destination is a descendant. That faulty default for non-root moves passed. The root-destination case does catch an unconditional root default.

5. **[pre-existing]** `test_contract.py:96` — The same-key object rejection checks a number against a boolean. Skipping comparison of integer pairs in object members passed all tests. Add a rejection for `{"x": 1}` versus `{"x": 2}`.

6. **[pre-existing]** `test_contract.py:232` — The invalid source pointer case checks a missing slash. Accepting literal `~2` in `from` passed the suite. Use an existing key `"~2"` with source `"/~2"` so a missing key cannot mask the malformed escape.