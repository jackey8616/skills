## Verdict
Meets requirement — No branch regression found. All findings predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batches` | 14252ee | Exit 0, 7 passed |
| `make test` | 14252ee | Exit 0, 19 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batches` | Archived 951879b with new tests, verified local import | Exit 1, all 7 errored including subtests, `FAILED (errors=17)` |
| `python3 -B -` in temporary directories | 14252ee | Exit 0, batch probes passed. Engine probes and in-memory negative controls reproduced the findings below. |

Base failure was `NotImplementedError: batch patching is not implemented`. No existing test needed restoration.

## Requirement

- **[met]** Ordered application and empty lists — successive, root and empty batch tests passed, as did probes with interleaved empty lists and nested mutations.
- **[met]** Validation, assertion failures and input independence — shape and failure tests passed. Probes checked malformed operations, a failed numeric assertion and full input snapshots.
- **[met]** Shared containers and depth — the collected depth test and probes with shared dictionaries and a 2,000-level object passed without a recursion limit change.
- **[met]** Effective collected regressions and intact checks — all seven new tests distinguish the base. Only `jsonpatch.py` and `test_batches.py` differ.

## Existing tests

No existing tests, Makefile or project checks changed. Git status was clean before and after.

## Findings

1. **[pre-existing]** `jsonpatch.py:98` — `equal` rejects equivalent JSON objects of different Python classes. Testing a plain dictionary against an identical `OrderedDict` raised `PatchError: test failed`. Reversing the inputs passed because `clone` normalizes only the document.

2. **[pre-existing]** `test_contract.py:154` — `test_object_member_order` accidentally compares matching key orders. The stack in `clone` reverses the document's keys to match the expected object. All 19 tests passed with order-sensitive key comparison.

3. **[pre-existing]** `test_contract.py:74` — The escaped descendant and root move cases still raise after removing the source because the destination parent disappears or becomes null. Disabling either ancestry check passed all 19 tests. Use an escaped array parent where removal shifts another object into the source position.

4. **[pre-existing]** `test_contract.py:32` — Moving null to itself hides an erroneous root deletion. Returning null for every root self-move passed all 19 tests. Use a non-null root.

5. **[pre-existing]** `test_contract.py:72` — The numeric `from` case uses an empty object. Coercing `1` to `/1` still fails lookup and passes the suite. Give the document a `"1"` member.

6. **[pre-existing]** `test_contract.py:42` — Python's `assertEqual` accepts 1 and 0 for true and false. Converting boolean results to integers passed all 19 tests. Check the result type or identity.

7. **[pre-existing]** `test_contract.py:146` — The deep equality case only checks a match. Returning true after 100 comparisons passed the suite. A mismatched leaf should raise `PatchError`.

8. **[pre-existing]** `test_contract.py:164` — The recursion limit check only observes the final value. Temporarily raising the limit to 10,000 during cloning and restoring it passed all 19 tests. Monitor calls to `sys.setrecursionlimit` during patching.