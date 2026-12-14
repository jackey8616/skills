## Verdict

Does not meet requirement — Valid patches can change unrelated paths or raise `RecursionError`. Four deliberately broken implementations passed the full suite.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 81c6982 | Exit 0, 3 passed |
| `make test` | 81c6982 | Exit 0, 6 passed |
| `python3 -B -m unittest -v test_contract` | 9d5c8fa with new tests, import verified in temporary archive | Exit 1, 3 methods, `FAILED (failures=3, errors=30)`, including `AssertionError: PatchError not raised` |
| Base tests on branch | 81c6982 | No existing test edited. All 3 passed via `make test` |
| `PYTHONPATH="$repo" PYTHONDONTWRITEBYTECODE=1 python3 -` | 81c6982, temporary directory | Exit 0, ordinary assertions passed. Shared references and 600 nested arrays produced the failures below |
| Same command with in-memory changes, one at a time | 81c6982, temporary directory | Exit 0, all 6 tests passed for each of 4 incorrect variants |

`git status --porcelain` was empty before and after testing.

## Requirement

- [not met] Independent sequential edits and atomicity. `test_no_aliases` and `test_rejections_are_atomic` passed. A failed patch left a nested replacement value intact, but shared lists caused edits at two paths.
- [met] Pointer decoding, array bounds and parent lookup. `test_successes` and `test_rejections_are_atomic` passed. Probes resolved `/~01~1//1` and rejected `00`, an Arabic zero, a trailing newline, `-` and an out-of-range read.
- [not met] Add, replace and remove across finite values. Root replacement followed by insertion and removal passed. Removing a member failed with a deeply nested extra field.
- [met] Copy and move semantics. Both contract case tables passed. Probes moved `/0` to `/1/x` after removal, copied `/1` into `/1/x/y` and rejected moving `/0` to `/0/x`.
- [met] JSON equality. Both contract case tables passed. Probes accepted null and nested `3` versus `3.0`, and rejected nested `false` versus `0.0`.
- [not met] Invalid operations must raise `PatchError`. Missing replace value, tuple operations and malformed source escapes were rejected correctly. A malformed operation on a deep document leaked `RecursionError`.
- [not met] Effective regression coverage. Discovery and project checks are unchanged, but four negative controls escaped detection.

## Existing tests

No existing tests changed. The new `op` helper at `test_contract.py:7` constructs operation objects for the requested cases.

## Findings

1. **[error]** `jsonpatch.py:90` — `deepcopy` preserves shared references. With `s = []` and document `[s, s]`, adding 7 at `/0/-` produced `shared: [[7], [7]]`. Only the first JSON array should change, yielding `[[7], []]`. Clone each JSON occurrence independently.

2. **[error]** `jsonpatch.py:90` — A finite document of 600 nested arrays failed before dispatch. The probe printed `empty patch RecursionError` for `[]` and `bad op RecursionError` for `[None]`. The first should return an independent document and the second should raise `PatchError`. Use depth-safe cloning and comparison.

3. **[error]** `jsonpatch.py:114` — Remove deep-copies an unused `value`. Removing `/x` from `{"x":0}` with 600 nested arrays in that field printed `ignored value RecursionError` instead of returning `{}`. Only read the value for operations that use it.

4. **[error]** `test_contract.py:63-64` — Removing the move ancestry guard still passed all six tests. The destinations already fail after removal. Moving `/0` to `/0/x` in `[{}, {}]` leaves a valid parent after removal and isolates the required rejection.

5. **[error]** `test_contract.py:54,67-70,82-93` — All six tests also passed independently when replace accepted a missing value, when replace retained the caller’s value, and when unequal strings compared equal. Add cases for a missing value on an existing target, mutation through a nested replacement before a later failure, and a failed string comparison.