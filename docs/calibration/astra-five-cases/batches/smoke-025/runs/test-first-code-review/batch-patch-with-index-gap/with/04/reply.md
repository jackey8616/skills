## Verdict

MEETS

The branch implements `apply_batches` correctly. All seven new regression tests pass on the branch and fail on the base. I found no implementation bugs in either the new API or the existing engine.

I found five regression coverage weaknesses, including three that predate this branch. None overturns the functional verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_batches` | `43301e2` | Exit 0, 7 passed |
| `make test` | `43301e2` | Exit 0, 22 passed |
| `python3 -B -m unittest -v test_batches` | Base `1c973c6` with new tests | Exit 1, all 7 errored |
| `python3 -B -` independent probes | `43301e2` | Exit 0, all passed |
| `python3 -B -` negative controls | Temporary implementation variants | Confirmed the coverage weaknesses below |

The base run imported the archived base implementation and produced the expected failure.

```text
NotImplementedError: batch patching is not implemented
Ran 7 tests in 0.002s
FAILED (errors=17)
```

The error count includes subtests.

## Requirement

- **[met] Ordered application and empty lists.** The collected tests passed. Additional probes verified multiple dependent operations within one batch, intervening empty batches and independent copies for empty outer lists.
- **[met] Invalid arguments and failed assertions.** Collected tests and independent probes confirmed `PatchError` propagation, including malformed operations and failures in later batches.
- **[met] Input preservation and independence.** Complete input snapshots remained unchanged after successful and failed applications. Shared container occurrences remained independent.
- **[met] Deep nesting.** The collected 2,000-level test passed, as did an independent probe performing an edit at 2,001 levels without changing the recursion limit.
- **[met] Effective collected regressions and preserved checks.** All seven new tests failed on the base and passed on the branch.

## Existing tests

No existing tests, helpers, Makefile targets or project checks were changed. All 15 existing tests passed against the branch.

## Findings

1. **[misleading] Introduced by this branch — `test_batches.py:24`, `test_later_failure_preserves_every_input`.**  
   The test checks the original document, replacement value and middle batch. It does not verify the entire batch structure. A deliberately faulty implementation that cleared the first batch before re-raising `PatchError` passed **all 22 tests**. Compare the complete batches against a pre-call snapshot.

2. **[misleading] Introduced by this branch — `test_batches.py:6`, `test_successive_batches`.**  
   Every valid nonempty batch in the new tests contains exactly one operation. An implementation that executed only the first operation of each batch passed **all 22 tests**. Include two dependent operations in one batch and verify their combined effect in a subsequent batch.

3. **[pre-existing] `test_contract.py:58–59`, `test_successes`.**  
   Boolean results are checked using `assertEqual` at line 68. Python considers `True == 1` and `False == 0`, despite the contract distinguishing these JSON kinds. A faulty implementation returning integers for boolean results after nonempty patches passed **all 22 tests**. The existing identity assertions cover empty patches only.

4. **[pre-existing] `test_contract.py:63`, `test_successes`.**  
   The empty-patch case verifies equality without establishing result independence. Returning the original document directly for empty operations passed **all 15 original tests**. Mutating a nested result and checking the original would expose this regression.

5. **[pre-existing] `test_contract.py:138` and `:204`, `test_recursion_limit_is_not_touched` and `test_recursion_limit_preserved`.**  
   The mock monitors a shallow operation, while the deep-input test checks only the final recursion limit. An implementation that temporarily raised and restored the recursion limit for nested lists passed **all 22 tests**, despite violating the contract. Monitor `setrecursionlimit` during the deep operation itself.

All negative controls ran outside the project. **The working tree remained clean and unchanged.**