## Verdict

Meets requirement. I found no implementation defect in the branch or the supplied engines. The findings below are pre-existing gaps in regression coverage.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | e275d38 | Exit 0, 9 passed |
| `make test` | e275d38 | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | 0ac71c4 with new tests | Exit 1, 9 tests, `FAILED (errors=14)` including subtests. Confirmed import from the extracted base. |
| `python3 -B -` with project on `PYTHONPATH` | e275d38 | Exit 0, all independent summary probes passed |
| `python3 -B -` with unittest and individual mutations in temporary extracts | 0ac71c4 and e275d38 | Exit 0. The findings identify incorrect variants that passed. |

Base failure excerpt was `NotImplementedError: history summary is not implemented`. No existing test file changed. Both porcelain status checks were clean.

## Requirement

- [met] Canonical order, final patched values and local prepatch conflicts. The readiness and conflict tests passed, as did a probe with a root conflict, root replacement, an empty ID, a child and a waiting Unicode ID.
- [met] Exact fields, integer counts, occurrence depth and fresh results. The nested, shared and independence tests passed. Probes checked shared objects containing mixed scalars and empty containers, repeated calls and empty histories.
- [met] Subclasses, full bounds and unchanged recursion limit. The subclass, deep and full-patch tests passed. A probe combined 40 transactions, 30 deep comparisons each and 2,000 nested objects while blocking recursion-limit changes.
- [met] Validation, patch errors and input preservation. The error and success tests passed. Probes checked mixed dependencies, 41 entries, a descendant move and a late removal failure, including patch causes and unchanged inputs.
- [met] Effective collected tests and preserved project checks. All nine new tests failed on base. The diff only replaces the summary stub and adds `test_summary.py`.

## Existing tests

No existing tests or runner files changed. New helpers `op`, `patch`, `merge` and `row` at `test_summary.py:8–23` construct inputs and expected records. The spy at `test_summary.py:105` checks the recursion-limit requirement.

## Findings

1. **[pre-existing]** `test_contract.py:80` — The merge tests do not distinguish a named non-root base from root or verify a right-only change when left equals base. All 19 tests passed with either defect introduced separately at `history.py:56` or `jsonmerge.py:84`.
2. **[pre-existing]** `test_contract.py:117` — The absent-role cases check snapshots but never assert the merged value. Dropping a present base member on a delete/edit conflict passed all 19 tests. Reusing one absent snapshot within a merge also passed because the identity checks only see one absence per merge.
3. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without checking contents. Replacing transaction values equal to `[[], []]` with `[]` passed. The root transition at lines 172–175 checks only the later add, so making root removal a no-op also passed all 19 tests.
4. **[pre-existing]** `test_contract.py:197` — A nonempty exception string does not establish that the patch message or cause survived. Raising `HistoryError('oops') from None` passed all 19 tests.
5. **[pre-existing]** `test_contract.py:81` — The collected patch cases leave move, pointer decoding and boolean versus number equality unguarded. Treating move as copy, returning raw pointer tokens or letting patch tests equate booleans with numbers each passed all 19 tests.
6. **[pre-existing]** `test_contract.py:95` — The path-order test exercises slash escaping but no literal tilde. Removing tilde escaping from `jsonmerge.pointer` passed all 19 tests.
7. **[pre-existing]** `test_contract.py:209` — Converting the reversed transactions to plain `list` loses the outer subclass. All 10 base tests passed when the builder rejected list subclasses. The new summary subclass test now exercises that path.
8. **[pre-existing]** `test_history.py:6` — The two legacy tests use only an empty list and `None`. Disabling the entire evaluation loop in `fork_history.build_history` passed all 19 tests.