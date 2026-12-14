## Verdict

Meets requirement — The batch API passed the functional probes. All seven new tests failed on the base. The inherited issues below do not affect this verdict.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batches` | a3a0019 | 7 passed, exit 0 |
| `make test` | a3a0019 | 19 passed, exit 0 |
| `python3 -B -m unittest test_batches` | 2cb53b7 with new tests | 7 tests, exit 1, `FAILED (errors=17)` including subtests. The temporary base module raised `NotImplementedError: batch patching is not implemented`. |
| `python3 -B -` with independent batch probes | a3a0019 | All passed, exit 0 |
| `python3 -B -` with comparison probes and in-memory faults | Both revisions | Exit 0. Findings below identify which faults escaped detection. |

No existing test changed, so the full run included all 12 original tests.

## Requirement

- **[met]** Ordered application and empty lists passed the successive, root and empty-list tests plus a copy, empty batch and nested append sequence.
- **[met]** Invalid shapes, malformed operations and failed assertions raised `PatchError` in the rejection tests and probes using `False`, an inner iterator, a missing operation and a late mismatch.
- **[met]** Deep independence and failure atomicity passed the copy and failure tests. Separate probes checked full input snapshots and mutated a result made from shared dictionaries.
- **[met]** Shared occurrences and deep nesting passed `test_deep_and_shared_values` and a 2,001-level dictionary insertion and comparison with unchanged recursion limit.
- **[met]** Discovery ran all seven new regressions. The base stub failed them. The diff preserved existing tests, Makefile and project checks.

## Existing tests

No existing tests or helpers changed. Git status was clean before and after testing.

## Findings

1. **[misleading]** `test_batches.py:24` — Branch-added `test_later_failure_preserves_every_input` checks the middle batch and an external reference to the replacement, but misses changes to the first and last operations. Clearing the failing batch before re-raising left all 19 tests green. The actual implementation preserved every input in the independent probe.

2. **[pre-existing]** `jsonpatch.py:98` — `equal` rejects equivalent JSON objects represented by dictionary subclasses. On both revisions, testing an `OrderedDict(a=1)` against itself raised `PatchError: test failed`. Cloning normalizes the document to `dict`, then equality requires identical Python types.

3. **[pre-existing]** `test_contract.py:154` — `test_object_member_order` supplies keys `b,a` and expects `a,b`. The clone stack reverses the input to `a,b` before comparison. An order-sensitive key comparison passed all 19 tests. Testing both expected orders would expose it.

4. **[pre-existing]** `test_contract.py:74` — The escaped descendant move in `test_rejections_are_atomic` still fails on a missing parent after removing the source. The root move at line 76 similarly fails on a null parent. All 19 tests passed with ancestry checks limited to array documents. An escaped key inside an array with a second element that shifts into place would isolate the escaped case.

5. **[pre-existing]** `test_contract.py:58` — The invalid operations string `'add'` still raises on its first character if the engine accepts strings as operation sequences. All 19 tests passed with that fault, which silently accepts an empty string.

6. **[pre-existing]** `test_contract.py:52` — `test_successes` uses Python equality for boolean results. Returning integers `1` and `0` for `True` and `False` passed all 19 tests despite the contract distinguishing those values.

7. **[pre-existing]** `test_contract.py:47` — The empty-patch case checks equality without testing independence. Returning the original document for empty operations passed all 12 base tests. The new batch tests now catch that fault.