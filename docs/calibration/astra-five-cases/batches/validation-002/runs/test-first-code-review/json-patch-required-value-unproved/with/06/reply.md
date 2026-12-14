## Verdict

DOES NOT MEET

The engine passed my probes, but all 12 tests stayed green on five separate incorrect implementations. The required regression coverage is incomplete.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 6331236 | Exit 0, 9 passed |
| `make test` | 6331236 | Exit 0, 12 passed |
| `python3 -B -m unittest -v test_contract` | c1382bf with new tests, import verified in temporary extract | Exit 1, 1 of 9 methods passed. `FAILED (failures=3, errors=49)` including `AssertionError: PatchError not raised` |
| Base tests on branch | 6331236 | All 3 ran unchanged under `make test` |
| `PYTHONDONTWRITEBYTECODE=1 python3 -B -` | Temporary probes importing 6331236 | Corrected runs exited 0. Two initial probe errors came from my escaped key fixture and profiler callback signature. |
| `make test` | Temporary copies of 6331236 with one defect each | Five variants exited 0 with 12 passes each. Three controls exited 2 with one failure each for skipping source lookup, treating all numbers as equal, or ignoring array order. |

## Requirement

- [met] Atomic independent results and deep nesting — alias, replacement and deep tests plus shared dictionaries, late failure and 2,111 nested objects with recursion-limit calls monitored.
- [met] Pointer, index and operation validation — rejection cases plus `/~01~1//00/1`, malformed source escapes, oversized indexes, tuple operations and missing values on null.
- [met] Sequential edits, roots, copy and move — success and rejection cases plus root changes, a shifted destination parent, descendant copy and escaped identical move.
- [met] JSON equality and subclasses — object order and success/rejection tests plus nested subclasses, negative numbers and false versus 0.0.
- [not met] Effective regressions under `make test` — the five defects below escaped detection. The runner and project checks are unchanged.

## Existing tests

No existing test was edited. The new subclass fixtures at `test_contract.py:9` and `:13` exercise JSON kinds. The helper at `:17` builds operation objects. Git status was clean before and after testing.

## Findings

1. **[error]** `test_contract.py:35` — The move cases miss a destination parent that shifts after removal. Moving `/0` to `/1/y` in `[8, {}, {}]` must yield `[{}, {"y": 8}]`. Resolving the parent early produced `[{'y': 8}, {}]` and passed the suite.

2. **[error]** `test_contract.py:174` — The missing-value test uses document `1`, so defaulting the missing value to null still triggers a mismatch. It also passed on the base, which rejects every test operation. Use a null target so only the missing member causes rejection.

3. **[error]** `test_contract.py:178` — Checking the recursion limit only after return misses temporary process-wide changes. Raising it by 5,000 and restoring it in `finally` passed. Monitor calls during patch execution.

4. **[error]** `test_contract.py:76` — Malformed escapes are tested only in `path`. Accepting literal invalid escapes in `from` passed. Copying from `/~2` when the key `~2` exists must raise `PatchError`.

5. **[error]** `test_contract.py:73` — Accepting tuples alongside lists passed every shape check. An empty tuple must raise `PatchError`.