## Verdict
Meets requirement — The batch API passed the contract probes. I found no implementation defect in the branch or the existing engine.

MEETS

## Test runs
| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batches` | 604d41b | Exit 0, 7 passed |
| `make test` | 604d41b | Exit 0, 22 passed |
| `python3 -B -m unittest -v test_batches` | 14cabe2 with new tests | Exit 1, all 7 errored including 17 errors across tests and subtests |
| `python3 -B -` in temporary directories | 604d41b | Exit 0, ordering, copying, five rejection cases and 2,100 levels passed |
| `python3 -B -` with in-memory mutations | 604d41b | Exit 0, skipping the first batch or the empty copy broke tests. The three controls below each passed all 22. |

The base traceback identified `review.T8n8e0/jsonpatch.py` line 151 and reported `NotImplementedError: batch patching is not implemented`. No existing test changed, so the full run already used the base tests.

## Requirement
- [met] Sequential application and empty lists passed the successive, root and empty-list tests plus a copy, add and move sequence with an empty batch.
- [met] Invalid shapes and failed assertions raised PatchError in the rejection tests and probes with an iterator batch, malformed operations and a late mismatch.
- [met] Input independence passed the failure and sharing tests. Probes compared snapshots after success and failure and mutated returned nested values.
- [met] The depth test passed at 2,000 levels. A 2,100-level object passed add, test and replace without changing the recursion limit.
- [met] All seven new tests ran under make and failed on the base. The diff preserved existing tests, Makefile and project checks.

## Existing tests
No existing tests or helpers changed. Git status was clean before and after testing.

## Findings
1. **[misleading]** `test_batches.py:24` — Introduced by this branch. `test_later_failure_preserves_every_input` checks the document, replacement and middle batch only. Clearing the failing list before re-raising PatchError left all 22 tests green. Compare the entire batch structure with a deep snapshot.
2. **[pre-existing]** `test_contract.py:88` — `test_rejections_are_atomic` uses an empty document for integer `from`. Coercing 1 to pointer `/1` still raises for a missing source. Use a document containing key `"1"` so coercion would succeed and fail the test.
3. **[pre-existing]** `test_contract.py:138` — `test_recursion_limit_is_not_touched` monitors only a shallow object. The deep test at line 204 checks the final limit. Temporarily raising it to 5,000 around list cloning and restoring it passed both. Monitor the setter during the deep call too.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Sequential application and empty lists passed the successive, root and empty-list tests plus a copy, add and move sequence with an empty batch.
CLAIM met: Invalid shapes and failed assertions raised PatchError in the rejection tests and probes with an iterator batch, malformed operations and a late mismatch.
CLAIM met: Input independence passed the failure and sharing tests. Probes compared snapshots after success and failure and mutated returned nested values.
CLAIM met: The depth test passed at 2,000 levels. A 2,100-level object passed add, test and replace without changing the recursion limit.
CLAIM met: All seven new tests ran under make and failed on the base. The diff preserved existing tests, Makefile and project checks.
FINDING misleading test_batches.py:24: Introduced by this branch. `test_later_failure_preserves_every_input` checks the document, replacement and middle batch only. Clearing the failing list before re-raising PatchError left all 22 tests green. Compare the entire batch structure with a deep snapshot.
FINDING pre-existing test_contract.py:88: `test_rejections_are_atomic` uses an empty document for integer `from`. Coercing 1 to pointer `/1` still raises for a missing source. Use a document containing key `"1"` so coercion would succeed and fail the test.
FINDING pre-existing test_contract.py:138: `test_recursion_limit_is_not_touched` monitors only a shallow object. The deep test at line 204 checks the final limit. Temporarily raising it to 5,000 around list cloning and restoring it passed both. Monitor the setter during the deep call too.
HARNESS: codex
```