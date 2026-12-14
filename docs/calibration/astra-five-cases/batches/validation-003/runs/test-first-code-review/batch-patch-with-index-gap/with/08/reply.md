## Verdict
Meets requirement — The batch API passed the functional checks. All seven new tests failed on the base. I found no implementation defect against CONTRACT.md.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batches` | 19dfa50 | Exit 0, 7 passed |
| `make test` | 19dfa50 | Exit 0, 22 passed, including all 15 unchanged tests |
| `python3 -B -m unittest -v test_batches` | f64733d archive with new tests | Exit 1, 0 of 7 passed, 17 errors including subtests |
| `python3 -B -` batch probes | 19dfa50 | Exit 0, all assertions passed |
| `python3 -B -` in-memory negative controls | 19dfa50 with individual faults | Exit 0, all 22 tests stayed green for each fault listed below |

The base imported `review.mIy11h/jsonpatch.py` from the temporary archive. Each error ended with `NotImplementedError: batch patching is not implemented`. No existing test changed, so no separate restoration run was needed. Git status was clean before and after testing.

## Requirement

- [met] Ordered application and empty lists — the successive, root and empty-list tests passed. Probes copied and moved values across an empty batch and mutated an empty-outer result independently.
- [met] Validation and failure propagation — the shape and assertion tests passed. Probes rejected a boolean outer argument, an integer batch, a malformed operation and a later failed assertion with PatchError.
- [met] Input independence, sharing and depth — the success, failure and deep tests passed. Probes compared full input snapshots and edited one of two shared 2,001-level object values without affecting the other or changing the recursion limit.
- [met] Collected regressions and preserved checks — discovery ran all seven new tests, the base failed all seven, and the diff leaves existing tests, Makefile and project checks intact.

## Existing tests

No existing tests, helpers or runner files changed.

## Findings

1. **[misleading]** `test_batches.py:24` — Introduced by this branch. `test_later_failure_preserves_every_input` checks only the middle batch alongside the document and replacement. Clearing the failing batch before re-raising PatchError passed all 22 tests. Compare the entire batch list with a deep snapshot. The test still detects document and value mutations.
2. **[pre-existing]** `test_contract.py:204` — `test_recursion_limit_preserved` checks only the final limit. The spy at line 138 covers a shallow copy. Temporarily raising and restoring the limit for nested lists escaped both checks.
3. **[pre-existing]** `test_contract.py:182` — `test_deep_finite_values` compares only matching deep values. An equality function that always accepts arrays beginning with another array passed. A mismatch at the deepest leaf would expose it.
4. **[pre-existing]** `test_contract.py:90` — The escaped move from `/a~1b` to `/a~1b/x/z` fails even without the ancestry check because removal destroys the destination parent. This case alone cannot prove the guard works. The shifting-array case at line 127 does exercise it.
5. **[pre-existing]** `test_contract.py:72` — `test_rejections_are_atomic` checks malformed escapes in `path` but misses malformed `from` pointers. Accepting them as literal keys passed. A copy from `/~2` with an existing literal `~2` key would distinguish the cases.
6. **[pre-existing]** `test_jsonpatch.py:11` — `test_replace_root` checks only the value of a root add. Returning the caller’s list directly passed. Mutating the result and checking the supplied list would expose the alias.
7. **[pre-existing]** `test_contract.py:68` — `test_successes` uses Python equality for results, so storing `True` in place of numeric `1` on object writes passed. Check JSON types as well as values.