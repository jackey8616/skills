## Verdict

Does not meet requirement — one new regression test passes on the base, contrary to the explicit test requirement.

The functional verdict for `merge3` itself is

MEETS

I found no implementation defect in either module. The pre-existing JSON test gaps do not affect the merge verdict.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | 94a6d76 | Exit 0, 7 passed |
| `make test` | 94a6d76 | Exit 0, 22 passed |
| Same targeted command in verified base archive | e184dfd with new tests | Exit 1, 1 passed, 6 affected, `FAILED (failures=2226, errors=2)` counting subtests |
| `python3 -B -` in temporary directories | Working tree | 1,000 seeded oracle comparisons, validation, ownership, transitive overlap, empty output and 160-line checks passed, exit 0 |
| `python3 -B -` with in-memory negative controls | Working tree | Exit 0, surviving mutations detailed below |

The base returned `[('conflict', ['a', 'b'], ['x', 'b'], ['a', 'y'])]` where the new test expected `[('ok', ['x', 'y'])]`. My first full-bound probe exited 1 with `AssertionError`. I corrected its expectation because both sides delete overlapping suffixes of different lengths.

## Requirement

- **[met]** Validation, opaque strings and input preservation passed the validation and opaque-line tests plus mixed newline and invalid-input probes.
- **[met]** Canonical LCS, gap edits and the full bound passed the exhaustive and full-bound tests plus 1,000 extra comparisons and a 160-line repeated input. The implementation uses no external dependencies and a suffix length table.
- **[met]** Region ordering, projection, conflicts and chunk normalization passed boundary and transitive tests plus separate probes for overlapping edits and disjoint deletions yielding `[]`.
- **[met]** Fresh payloads passed mutation tests and identity checks across the randomized results.
- **[not met]** All seven new tests run under `make test`, but only six fail on the base.

## Existing tests

No existing test, Makefile or project check changed. All 15 original tests ran in the suite. The new helpers `all_alignment_oracle` and `oracle` independently check alignment ties and region semantics. Git status was clean before and after testing.

## Findings

1. **[error]** `test_merge_contract.py:109` — **Branch introduced.** `test_conflict_keeps_common_edges` passes the base whole-document fallback. Add unchanged outer lines and expect separate surrounding ok chunks to distinguish that fallback while keeping the common edges inside the conflict.

2. **[error]** `test_merge_contract.py:149` — **Branch introduced.** Every payload in the ownership fixture has a different value and is shorter than each input. All seven tests passed when whole-document conflicts returned the three input lists directly. Mutate the payloads of such a conflict and verify the inputs stay intact.

3. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` supplies opposite key orders, but `clone` reverses the document order before comparison. All 12 JSON tests passed with order-sensitive key comparison. Test both permutations.

4. **[pre-existing]** `test_json_contract.py:89` — `test_rejections_are_atomic` still passes when descendant checks run only for array documents. Removing the object source leaves a missing parent, and removing the root leaves null. Both independently trigger rejection. These rows establish rejection only. The array case on line 90 does isolate the ancestry rule.

5. **[pre-existing]** `test_json_contract.py:62` — `test_successes` checks equality alone for an empty patch. All 12 JSON tests passed when empty patches returned the original document. Mutating a nested result would expose the alias.

6. **[pre-existing]** `test_json_contract.py:73` — `test_rejections_are_atomic` misses non-list sequences. All 12 JSON tests passed when the engine accepted tuples of operations.