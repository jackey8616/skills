## Verdict

Meets requirement — the batch API passed the functional checks. The findings below distinguish incomplete test assertions from observed engine behavior.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batches` | 4979dcd | Exit 0, 7 passed |
| `make test` | 4979dcd | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_batches` | 2e6f249 with new tests | Exit 1, all 7 errored including subtests. Verified import from `review.sn1vhjx8/jsonpatch.py` |
| Base tests on branch | 4979dcd | All 12 ran unchanged in the suite |
| `python3 -B -c` with project on PYTHONPATH | 4979dcd, temporary directory | Exit 0, batch probes passed. Separate engine and mutation probes reproduced the findings below |

Base output included `NotImplementedError: batch patching is not implemented` and `FAILED (errors=17)`.

## Requirement

- [met] Ordered application and empty lists. The successive and empty batch tests passed, as did a copy, add and move sequence with an intervening empty batch and an empty outer list over shared objects.
- [met] Invalid batches and failed assertions raise PatchError. Shape and root tests passed. Probes rejected a boolean outer argument, tuple batch, missing operation fields, malformed escape and failed nested assertion.
- [met] Input independence on success and failure. The later-failure and successive tests passed. Probes compared complete input snapshots after result mutation and late errors.
- [met] Sharing and depth. The deep and shared test passed. A 2,100-level object survived add, test and leaf replacement with the original and recursion limit intact.
- [met] All seven new tests were collected and failed on base. Only jsonpatch.py and test_batches.py changed. The Makefile and project checks are intact.

## Existing tests

No existing tests or helpers changed. Git status was clean before and after review.

## Findings

1. **[misleading]** `test_batches.py:24` — Introduced here. `test_later_failure_preserves_every_input` checks the document, replacement value and middle batch only. Clearing the failing list before re-raising PatchError still passed all 19 tests. Compare the entire batch structure with a deep snapshot. The actual implementation preserved it.

2. **[pre-existing]** `jsonpatch.py:98` — `equal` rejects equivalent JSON objects when their Python container types differ. With the same `OrderedDict(k=1)` as document and root test value, I got `PatchError: test failed`. `clone` converts the document to plain dict at line 79. This affects callers using dict subclasses for string-keyed JSON objects.

3. **[pre-existing]** `test_contract.py:154` — `test_object_member_order` compares keys in the same order because `clone` processes pending members last-in-first-out, reversing the document to match the expected value. All 19 tests passed with order-sensitive key comparison. Testing both expected orders would expose it.

4. **[pre-existing]** `test_contract.py:64` — In `test_rejections_are_atomic`, a missing move source silently defaulting to the root still raises because moving the root to `/a` is forbidden. All 19 tests passed with this default. A missing source with destination `""` would expose the bug.

5. **[pre-existing]** `test_contract.py:74` — The escaped descendant move also fails because removal deletes the destination parent. All 19 tests passed when the ancestry check skipped paths containing a decoded slash. Moving `/0` to `/0/a~1b` in `[{}, {}]` exposed that faulty variant because the second object shifts into place.